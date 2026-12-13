import asyncio
import json
import secrets
import time
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictInt, field_validator

from . import sources
from .domain import adaptation, generate, identifier, now, player_view, token_hash
from .storage import database

COOKIE = "quizzes_session"


def policy(request: Request, response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("origin")
    try:
        parsed = urlsplit(origin) if origin else None
        mismatched = parsed is not None and (
            parsed.netloc != request.headers.get("host")
            or parsed.scheme != request.url.scheme
        )
    except ValueError:
        mismatched = True
    if mismatched or request.headers.get("sec-fetch-site") not in (
        None,
        "same-origin",
        "none",
    ):
        raise HTTPException(403, "Откройте приложение с того же сайта")


router = APIRouter(dependencies=[Depends(policy)])


def profile(request: Request, response: Response) -> str:
    token = request.cookies.get(COOKIE, "")
    with database() as db:
        row = db.execute(
            "SELECT id FROM profiles WHERE id=?", (token_hash(token),)
        ).fetchone()
        if row:
            return row["id"]
        token = secrets.token_urlsafe(32)
        pid = token_hash(token)
        db.execute("INSERT INTO profiles(id) VALUES(?)", (pid,))
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/api/quizzes",
        max_age=31536000,
    )
    return pid


Profile = Annotated[str, Depends(profile)]


def fail(stage: str, message: str, code: int = 422):
    raise HTTPException(code, {"stage": stage, "message": message})


def owned_quiz(db, quiz_id: str, pid: str):
    row = db.execute(
        """SELECT q.*,b.topic_id FROM quizzes q JOIN batches b ON b.id=q.batch_id
        WHERE q.id=? AND b.profile_id=?""",
        (quiz_id, pid),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Опросник не найден")
    return row


def quiz_view(db, quiz) -> dict:
    revision = db.execute(
        "SELECT * FROM revisions WHERE quiz_id=? AND number=?",
        (quiz["id"], quiz["revision"]),
    ).fetchone()
    return {
        "id": quiz["id"],
        "batch_id": quiz["batch_id"],
        "revision": quiz["revision"],
        "status": quiz["status"],
        **json.loads(revision["payload"]),
    }


def attempt_view(row) -> dict:
    completed = row["completed_at"] is not None
    return {
        "id": row["id"],
        "quiz_id": row["quiz_id"],
        "revision": row["revision"],
        "answers": json.loads(row["answers"]),
        "completed": completed,
        "score": row["score"],
        "created_at": row["created_at"],
        **player_view(json.loads(row["snapshot"]), completed),
    }


@router.get("/health")
def health():
    return {"status": "ok", "app": "quizzes", "stage": "ready"}


@router.get("/example-media/{filename}")
def example_media(filename: str):
    directory = Path(__file__).parent / "fixtures/media"
    if not filename or any(c not in "0123456789abcdef.jpgpng" for c in filename):
        raise HTTPException(404, "Изображение не найдено")
    path = directory / filename
    if not path.is_file():
        raise HTTPException(404, "Изображение не найдено")
    return FileResponse(path, headers={"Cache-Control": "public,max-age=86400"})


@router.get("/workspace")
def workspace(pid: Profile):
    with database() as db:
        batches = []
        for row in db.execute(
            """SELECT b.*,b.topic_snapshot AS payload FROM batches b
            WHERE profile_id=? ORDER BY created_at DESC""",
            (pid,),
        ):
            quizzes = [
                quiz_view(db, q)
                for q in db.execute(
                    "SELECT * FROM quizzes WHERE batch_id=? ORDER BY position",
                    (row["id"],),
                )
            ]
            batches.append(
                {
                    "id": row["id"],
                    "topic": json.loads(row["payload"]),
                    "option_count": row["option_count"],
                    "created_at": row["created_at"],
                    "quizzes": quizzes,
                }
            )
        attempts = [
            {
                "id": row["id"],
                "title": json.loads(row["snapshot"])["title"],
                "completed": row["completed_at"] is not None,
                "score": row["score"],
                "revision": row["revision"],
            }
            for row in db.execute(
                "SELECT * FROM attempts WHERE profile_id=? ORDER BY created_at DESC",
                (pid,),
            )
        ]
        return {
            "batches": batches,
            "attempts": attempts,
            "adaptation": adaptation(db, pid),
        }


@router.get("/topics")
def topics(mode: Literal["live", "examples"] = "live"):
    if mode == "examples":
        sources.load_examples()
    with database() as db:
        rows = [
            json.loads(row["payload"])
            for row in db.execute("SELECT payload FROM topics WHERE mode=?", (mode,))
        ]
        rows.sort(key=lambda t: (-int(t["period"].replace("-", "")), t["rank"]))
        if rows and mode == "live":
            rows = [r for r in rows if r["period"] == rows[0]["period"]]
        state = dict(db.execute("SELECT * FROM source_state").fetchone())
    return {"topics": rows, "source": state, "mode": mode}


@router.post("/topics/refresh")
async def refresh():
    await sources.refresh_topics()
    return topics("live")


class TopicInput(BaseModel):
    topic_id: str = Field(min_length=1, max_length=1000)


@router.post("/materials/prepare")
async def prepare(data: TopicInput, pid: Profile):
    with database() as db:
        row = db.execute("SELECT * FROM topics WHERE id=?", (data.topic_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Тема не найдена")
    topic = json.loads(row["payload"])
    if row["mode"] == "examples":
        return json.loads(row["materials"])
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        last = db.execute(
            "SELECT attempted_at FROM topics WHERE id=?", (data.topic_id,)
        ).fetchone()[0]
        if time.time() - last < 60:
            fail(
                "materials",
                "Источник ограничивает частые запросы. "
                "Повторите через минуту; сохранённые материалы доступны.",
                429,
            )
        db.execute(
            "UPDATE topics SET attempted_at=? WHERE id=?", (time.time(), data.topic_id)
        )
    try:
        async with asyncio.timeout(50):
            material = await sources.prepare(topic)
    except TimeoutError:
        fail("materials", "Источники не ответили за 50 секунд. Повторите позже.", 504)
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ):
        fail(
            "materials",
            "Не удалось загрузить материалы или изображения. Повторите действие.",
            502,
        )
    with database() as db:
        db.execute(
            "UPDATE topics SET materials=?,prepared_at=? WHERE id=?",
            (json.dumps(material, ensure_ascii=False), now(), data.topic_id),
        )
    return material


@router.get("/materials")
def materials(topic_id: str):
    with database() as db:
        row = db.execute(
            "SELECT materials FROM topics WHERE id=?", (topic_id,)
        ).fetchone()
        if not row or not row["materials"]:
            raise HTTPException(404, "Сначала загрузите материалы")
        return json.loads(row["materials"])


@router.post("/batches", status_code=201)
def create_batch(data: TopicInput, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM topics WHERE id=?", (data.topic_id,)).fetchone()
        if not row or not row["materials"]:
            fail("generation", "Сначала загрузите материалы выбранной темы")
        state = adaptation(db, pid)
        bid = identifier()
        try:
            generated = generate(
                json.loads(row["materials"]), state["option_count"], bid
            )
        except ValueError as exc:
            fail("generation", str(exc))
        db.execute(
            "INSERT INTO batches VALUES(?,?,?,?,?,?)",
            (bid, pid, data.topic_id, now(), state["option_count"], row["payload"]),
        )
        for position, payload in enumerate(generated, start=1):
            material = json.loads(row["materials"])
            payload["source_context"] = {
                "topic": json.loads(row["payload"]),
                "article": material["article"],
                "fetched_at": material["fetched_at"],
            }
            qid = identifier()
            db.execute(
                "INSERT INTO quizzes(id,batch_id,position) VALUES(?,?,?)",
                (qid, bid, position),
            )
            db.execute(
                "INSERT INTO revisions VALUES(?,?,?,?)",
                (qid, 1, json.dumps(payload, ensure_ascii=False), now()),
            )
    return {"id": bid}


@router.get("/quizzes/{quiz_id}")
def read_quiz(quiz_id: str, pid: Profile):
    with database() as db:
        return quiz_view(db, owned_quiz(db, quiz_id, pid))


class QuestionEdit(BaseModel):
    id: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=1200)
    options: list[str] = Field(min_length=3, max_length=5)
    answer: str = Field(min_length=1, max_length=1000)
    explanation: str = Field(min_length=1, max_length=2000)

    @field_validator("prompt", "answer", "explanation")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Поле не должно быть пустым")
        return value.strip()

    @field_validator("options")
    @classmethod
    def options_valid(cls, value: list[str]) -> list[str]:
        options = [v.strip() for v in value]
        if any(not v or len(v) > 1000 for v in options):
            raise ValueError("Заполните варианты ответа (до 1000 символов)")
        if len({v.casefold() for v in options}) != len(options):
            raise ValueError("Варианты ответа должны различаться")
        return options


class QuizEdit(BaseModel):
    revision: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    questions: list[QuestionEdit] = Field(min_length=5, max_length=5)


@router.put("/quizzes/{quiz_id}")
def edit_quiz(quiz_id: str, data: QuizEdit, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        quiz = owned_quiz(db, quiz_id, pid)
        if quiz["revision"] != data.revision:
            fail("editing", "Редакция уже изменена. Откройте её заново.", 409)
        old = quiz_view(db, quiz)
        questions = {q["id"]: q for q in old["questions"]}
        if {q.id for q in data.questions} != set(questions) or len(questions) != 5:
            fail("editing", "Состав вопросов не должен изменяться")
        if not data.title.strip():
            fail("editing", "Введите название")
        updated = []
        for edit in data.questions:
            if edit.answer not in edit.options:
                fail("editing", "Правильный ответ должен быть одним из вариантов")
            original = questions[edit.id]
            updated.append({**original, **edit.model_dump()})
        payload = {
            "title": data.title.strip(),
            "questions": updated,
            "source_context": old["source_context"],
        }
        version = quiz["revision"] + 1
        db.execute(
            "INSERT INTO revisions VALUES(?,?,?,?)",
            (quiz_id, version, json.dumps(payload, ensure_ascii=False), now()),
        )
        db.execute(
            "UPDATE quizzes SET revision=?,status='draft' WHERE id=?",
            (version, quiz_id),
        )
        return quiz_view(db, owned_quiz(db, quiz_id, pid))


class ReadyInput(BaseModel):
    revision: int = Field(ge=1)
    status: Literal["draft", "ready"]


@router.put("/quizzes/{quiz_id}/status")
def set_status(quiz_id: str, data: ReadyInput, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        quiz = owned_quiz(db, quiz_id, pid)
        if quiz["revision"] != data.revision:
            fail("editing", "Редакция уже изменена. Откройте её заново.", 409)
        view = quiz_view(db, quiz)
        for question in view["questions"]:
            if not question["sources"] or question["answer"] not in question["options"]:
                fail("editing", "Проверьте ответы и источники")
        db.execute("UPDATE quizzes SET status=? WHERE id=?", (data.status, quiz_id))
        return {"status": data.status}


@router.post("/quizzes/{quiz_id}/attempts", status_code=201)
def start_attempt(quiz_id: str, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        quiz = owned_quiz(db, quiz_id, pid)
        if quiz["status"] != "ready":
            fail("playing", "Редактор должен отметить опросник готовым", 409)
        current = db.execute(
            """SELECT * FROM attempts WHERE profile_id=? AND quiz_id=?
            AND revision=? AND completed_at IS NULL ORDER BY created_at LIMIT 1""",
            (pid, quiz_id, quiz["revision"]),
        ).fetchone()
        if current:
            return attempt_view(current)
        payload = quiz_view(db, quiz)
        snapshot = {
            "title": payload["title"],
            "questions": payload["questions"],
            "source_context": payload["source_context"],
        }
        aid = identifier()
        epoch = adaptation(db, pid)["epoch"]
        db.execute(
            """INSERT INTO attempts
            (id,profile_id,quiz_id,revision,snapshot,created_at,epoch)
            VALUES(?,?,?,?,?,?,?)""",
            (
                aid,
                pid,
                quiz_id,
                quiz["revision"],
                json.dumps(snapshot, ensure_ascii=False),
                now(),
                epoch,
            ),
        )
        return attempt_view(
            db.execute("SELECT * FROM attempts WHERE id=?", (aid,)).fetchone()
        )


def owned_attempt(db, aid: str, pid: str):
    row = db.execute(
        "SELECT * FROM attempts WHERE id=? AND profile_id=?", (aid, pid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Попытка не найдена")
    return row


@router.get("/attempts/{attempt_id}")
def read_attempt(attempt_id: str, pid: Profile):
    with database() as db:
        return attempt_view(owned_attempt(db, attempt_id, pid))


class AnswerInput(BaseModel):
    question_id: str
    option: StrictInt = Field(ge=0, le=4)


@router.put("/attempts/{attempt_id}/answer")
def answer(attempt_id: str, data: AnswerInput, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = owned_attempt(db, attempt_id, pid)
        if row["completed_at"]:
            fail("playing", "Попытка уже завершена", 409)
        snapshot = json.loads(row["snapshot"])
        question = next(
            (q for q in snapshot["questions"] if q["id"] == data.question_id), None
        )
        if not question or data.option >= len(question["options"]):
            fail("playing", "Неизвестный вопрос или вариант ответа")
        answers = json.loads(row["answers"])
        answers[data.question_id] = data.option
        db.execute(
            "UPDATE attempts SET answers=? WHERE id=?",
            (json.dumps(answers), attempt_id),
        )
        return attempt_view(owned_attempt(db, attempt_id, pid))


@router.post("/attempts/{attempt_id}/finish")
def finish(attempt_id: str, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = owned_attempt(db, attempt_id, pid)
        if row["completed_at"]:
            return attempt_view(row)
        snapshot = json.loads(row["snapshot"])
        answers = json.loads(row["answers"])
        if len(answers) != len(snapshot["questions"]):
            fail("playing", "Ответьте на все пять вопросов")
        score = sum(
            q["options"][answers[q["id"]]] == q["answer"] for q in snapshot["questions"]
        )
        db.execute(
            "UPDATE attempts SET completed_at=?,score=? WHERE id=?",
            (now(), score, attempt_id),
        )
        return attempt_view(owned_attempt(db, attempt_id, pid))


@router.get("/adaptation")
def read_adaptation(pid: Profile):
    with database() as db:
        return adaptation(db, pid)


@router.post("/adaptation/reset")
def reset_adaptation(pid: Profile):
    with database() as db:
        db.execute("UPDATE profiles SET epoch=epoch+1 WHERE id=?", (pid,))
        return adaptation(db, pid)


@router.delete("/workspace")
def delete_workspace(pid: Profile):
    with database() as db:
        db.execute("DELETE FROM profiles WHERE id=?", (pid,))
    return {"ok": True}
