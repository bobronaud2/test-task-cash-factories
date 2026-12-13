import asyncio
import json
import re
import secrets
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictInt, field_validator

from . import generator
from .content import PERSONA, STORY, TOPICS
from .domain import (
    adaptation,
    advance,
    clamp,
    classify,
    context,
    identifier,
    mood_name,
    now,
    save_memories,
    token_hash,
)
from .feeds import news_view, refresh_news
from .storage import database

COOKIE = "companion_session"


def policy(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    try:
        origin = request.headers.get("origin")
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
        pid = token_hash(token)
        row = db.execute("SELECT id FROM profiles WHERE id=?", (pid,)).fetchone()
        if row:
            return pid
        token = secrets.token_urlsafe(32)
        pid = token_hash(token)
        stamp = now()
        db.execute(
            "INSERT INTO profiles(id,created_at,last_visit) VALUES(?,?,?)",
            (pid, stamp, "1970-01-01T00:00:00+00:00"),
        )
        advance(db, db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone())
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/api/companion",
        max_age=31536000,
    )
    return pid


Profile = Annotated[str, Depends(profile)]


def get_profile(db, pid: str):
    row = db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Профиль не найден. Обновите страницу.")
    return row


def recover_pending(db, pid: str):
    # A stopped worker must not block a conversation forever.
    for turn in db.execute(
        "SELECT * FROM turns WHERE profile_id=? AND status='pending'", (pid,)
    ).fetchall():
        if (
            datetime.fromisoformat(now()) - datetime.fromisoformat(turn["started_at"])
        ).total_seconds() > 65:
            db.execute(
                "UPDATE turns SET status='failed',error=? WHERE id=?",
                ("Ответ прервался. Сообщение сохранено; можно повторить.", turn["id"]),
            )


def state_view(db, pid: str) -> dict:
    p = get_profile(db, pid)
    messages = []
    for row in db.execute(
        """SELECT m.*,t.status AS turn_status,t.error AS turn_error
        FROM messages m LEFT JOIN turns t ON t.id=m.turn_id
        WHERE m.profile_id=? ORDER BY m.seq""",
        (pid,),
    ):
        feedback_row = db.execute(
            "SELECT style,topic_vote FROM feedback "
            "WHERE profile_id=? AND message_id=? AND epoch=?",
            (pid, row["id"], p["epoch"]),
        ).fetchone()
        messages.append(
            {
                "id": row["id"],
                "role": row["role"],
                "content": row["content"],
                "topic": row["topic"],
                "metadata": json.loads(row["metadata"]),
                "created_at": row["created_at"],
                "feedback": dict(feedback_row)
                if feedback_row
                else {"style": "neutral", "topic_vote": 0},
                "turn_id": row["turn_id"],
                "status": row["turn_status"],
                "error": row["turn_error"],
            }
        )
    return {
        "persona": PERSONA,
        "topics": TOPICS,
        "mode": p["mode"],
        "provider": generator.configuration(),
        "mood": {
            "value": p["mood"],
            "label": mood_name(p["mood"]),
            "energy": p["energy"],
        },
        "adaptation": adaptation(db, p),
        "messages": messages,
        "memories": [
            dict(r)
            for r in db.execute(
                "SELECT * FROM memories WHERE profile_id=? ORDER BY updated_at", (pid,)
            )
        ],
        "events": [
            dict(r)
            for r in db.execute(
                "SELECT * FROM events WHERE profile_id=? ORDER BY step", (pid,)
            )
        ],
        "story_complete": p["story_step"] >= len(STORY),
    }


@router.get("/health")
def health():
    return {"status": "ok", "app": "companion", "stage": "ready"}


@router.post("/session")
def session(pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        recover_pending(db, pid)
        p = get_profile(db, pid)
        if not db.execute(
            "SELECT 1 FROM turns WHERE profile_id=? AND status='pending'", (pid,)
        ).fetchone():
            advance(db, p)
        return state_view(db, pid)


@router.get("/state")
def read_state(pid: Profile):
    with database() as db:
        recover_pending(db, pid)
        return state_view(db, pid)


class ModeInput(BaseModel):
    mode: Literal["demo", "ollama"]


@router.put("/mode")
def set_mode(data: ModeInput, pid: Profile):
    if data.mode == "ollama" and not generator.configuration()["ollama_configured"]:
        raise HTTPException(
            422, "Задайте COMPANION_OLLAMA_MODEL на сервере и перезапустите API"
        )
    with database() as db:
        db.execute("UPDATE profiles SET mode=? WHERE id=?", (data.mode, pid))
        return state_view(db, pid)


class MessageInput(BaseModel):
    client_key: str = Field(min_length=8, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    text: str = Field(min_length=1, max_length=2000)
    news_id: str | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def nonempty(cls, value: str):
        if not value.strip():
            raise ValueError("Напишите сообщение")
        return value.strip()


def check_pending(db, pid: str):
    recover_pending(db, pid)
    if db.execute(
        "SELECT 1 FROM turns WHERE profile_id=? AND status='pending'", (pid,)
    ).fetchone():
        raise HTTPException(409, "Сначала дождитесь текущего ответа")


async def process_turn(turn_id: str, pid: str) -> dict:
    with database() as db:
        turn = db.execute(
            "SELECT * FROM turns WHERE id=? AND profile_id=?", (turn_id, pid)
        ).fetchone()
        if not turn:
            raise HTTPException(404, "Сообщение не найдено")
        ctx = context(db, get_profile(db, pid), turn)
        mode = turn["mode"]
        lease = turn["started_at"]
    try:
        async with asyncio.timeout(50):
            result = await generator.reply(ctx, mode)
    except (httpx.HTTPError, ValueError, TimeoutError, KeyError, TypeError):
        with database() as db:
            db.execute(
                (
                    "UPDATE turns SET status='failed',error=? WHERE id=? AND "
                    "status='pending' AND started_at=?"
                ),
                (
                    (
                        "Не удалось получить ответ модели. Переписка сохранена. "
                        "Повторите "
                        "или выберите сценарный режим."
                    ),
                    turn_id,
                    lease,
                ),
            )
            return state_view(db, pid)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        p = get_profile(db, pid)
        turn = db.execute("SELECT * FROM turns WHERE id=?", (turn_id,)).fetchone()
        if turn["status"] != "pending" or turn["started_at"] != lease:
            return state_view(db, pid)
        delta = 0
        reason = "Спокойный разговор: настроение не изменилось"
        if re.search(r"груст|устал|тяжело|одинок|тревож", turn["text"], re.I):
            delta, reason = -1, "Серьёзная тема разговора: Мира стала задумчивее"
        elif re.search(r"спасибо|радост|здорово|хороший день", turn["text"], re.I):
            delta, reason = 1, "Тёплый отклик в разговоре поддержал настроение Миры"
        mood = clamp(p["mood"] + delta, -3, 3)
        energy = clamp(p["energy"] + delta, 1, 5)
        meta = {
            "kind": "reply",
            "mode": mode,
            "mood_before": p["mood"],
            "mood_after": mood,
            "mood_delta": mood - p["mood"],
            "reason": reason,
            "adaptation": {
                k: ctx["adaptation"][k] for k in ("length", "initiative", "weights")
            },
            "article": ctx["article"],
        }
        db.execute(
            "UPDATE profiles SET mood=?,energy=? WHERE id=?", (mood, energy, pid)
        )
        db.execute(
            """INSERT INTO messages
            (id,profile_id,turn_id,role,content,topic,metadata,created_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (
                identifier(),
                pid,
                turn_id,
                "assistant",
                result,
                "news" if ctx["article"] else classify(turn["text"]),
                json.dumps(meta, ensure_ascii=False),
                now(),
            ),
        )
        db.execute(
            "UPDATE turns SET status='complete',error=NULL WHERE id=?", (turn_id,)
        )
        return state_view(db, pid)


@router.post("/messages")
async def send(data: MessageInput, pid: Profile):
    existing = None
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        p = get_profile(db, pid)
        existing = db.execute(
            "SELECT * FROM turns WHERE profile_id=? AND client_key=?",
            (pid, data.client_key),
        ).fetchone()
        if existing:
            snapshot = (
                json.loads(existing["article_snapshot"])
                if existing["article_snapshot"]
                else None
            )
            if (
                existing["text"] != data.text
                or (snapshot["id"] if snapshot else None) != data.news_id
            ):
                raise HTTPException(
                    409, "Этот ключ уже использован для другого сообщения"
                )
            return state_view(db, pid)
        check_pending(db, pid)
        article = None
        if data.news_id:
            row = db.execute(
                "SELECT * FROM articles WHERE id=?", (data.news_id,)
            ).fetchone()
            if not row:
                raise HTTPException(404, "Новость не найдена. Обновите ленту.")
            article = dict(row)
        tid, mid, stamp = identifier(), identifier(), now()
        db.execute(
            "INSERT INTO turns VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                tid,
                pid,
                data.client_key,
                p["mode"],
                data.text,
                json.dumps(article, ensure_ascii=False) if article else None,
                "pending",
                None,
                stamp,
                stamp,
            ),
        )
        db.execute(
            """INSERT INTO messages
            (id,profile_id,turn_id,role,content,topic,metadata,created_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (
                mid,
                pid,
                tid,
                "user",
                data.text,
                "news" if article else classify(data.text),
                "{}",
                stamp,
            ),
        )
        save_memories(db, pid, data.text, mid)
    return await process_turn(tid, pid)


@router.post("/turns/{turn_id}/retry")
async def retry(turn_id: str, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        turn = db.execute(
            "SELECT * FROM turns WHERE id=? AND profile_id=?", (turn_id, pid)
        ).fetchone()
        if not turn:
            raise HTTPException(404, "Сообщение не найдено")
        if turn["status"] == "complete":
            return state_view(db, pid)
        p = get_profile(db, pid)
        db.execute(
            (
                "UPDATE turns SET status='pending',mode=?,error=NULL,started_at=? "
                "WHERE id=?"
            ),
            (p["mode"], now(), turn_id),
        )
    return await process_turn(turn_id, pid)


@router.post("/story/advance")
def next_story(pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        advance(db, get_profile(db, pid), manual=True)
        return state_view(db, pid)


class MemoryInput(BaseModel):
    kind: Literal["name", "city", "work", "likes", "note"]
    value: str = Field(min_length=1, max_length=300)


@router.put("/memory")
def edit_memory(data: MemoryInput, pid: Profile):
    value = data.value.strip()
    if not value:
        raise HTTPException(422, "Введите факт")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        db.execute(
            """INSERT INTO memories(id,profile_id,kind,value,updated_at)
            VALUES(?,?,?,?,?)
            ON CONFLICT(profile_id,kind) DO UPDATE SET value=excluded.value,
            source_message_id=NULL,updated_at=excluded.updated_at""",
            (identifier(), pid, data.kind, value, now()),
        )
        return state_view(db, pid)


@router.delete("/memory/{memory_id}")
def delete_memory(memory_id: str, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        row = db.execute(
            "SELECT id FROM memories WHERE id=? AND profile_id=?", (memory_id, pid)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Факт не найден")
        db.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        return state_view(db, pid)


class FeedbackInput(BaseModel):
    style: Literal[
        "neutral", "shorter", "longer", "more_initiative", "less_initiative"
    ] = "neutral"
    topic_vote: StrictInt = Field(default=0, ge=-1, le=1)


@router.put("/messages/{message_id}/feedback")
def feedback(message_id: str, data: FeedbackInput, pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM messages WHERE id=? AND profile_id=? AND role='assistant'",
            (message_id, pid),
        ).fetchone()
        if not row or json.loads(row["metadata"]).get("kind") != "reply":
            raise HTTPException(404, "Ответ не найден")
        p = get_profile(db, pid)
        db.execute(
            """INSERT INTO feedback VALUES(?,?,?,?,?,?)
            ON CONFLICT(profile_id,message_id,epoch) DO UPDATE SET
            style=excluded.style,topic_vote=excluded.topic_vote,updated_at=excluded.updated_at""",
            (pid, message_id, p["epoch"], data.style, data.topic_vote, now()),
        )
        return state_view(db, pid)


@router.post("/adaptation/reset")
def reset_adaptation(pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        db.execute("UPDATE profiles SET epoch=epoch+1 WHERE id=?", (pid,))
        return state_view(db, pid)


@router.get("/news")
def news(mode: Literal["live", "examples"] = "live"):
    return news_view(mode)


@router.post("/news/refresh")
async def refresh():
    async with asyncio.timeout(20):
        await refresh_news()
    return news_view("live")


@router.delete("/session")
def delete_session(pid: Profile):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check_pending(db, pid)
        db.execute("DELETE FROM profiles WHERE id=?", (pid,))
    return {"ok": True}
