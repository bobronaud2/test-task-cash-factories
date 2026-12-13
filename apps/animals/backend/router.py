import json
import secrets
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictInt, model_validator

from .domain import (
    adaptation,
    context_key,
    identifier,
    interpret,
    knowledge,
    now,
    offsets,
    token_hash,
)
from .storage import database

COOKIE = "animals_session"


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
        if db.execute("SELECT id FROM profiles WHERE id=?", (pid,)).fetchone():
            return pid
        token = secrets.token_urlsafe(32)
        pid = token_hash(token)
        db.execute("INSERT INTO profiles(id,created_at) VALUES(?,?)", (pid, now()))
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/api/animals",
        max_age=31536000,
    )
    return pid


Profile = Annotated[str, Depends(profile)]


def get_profile(db, pid: str):
    row = db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Профиль не найден. Обновите страницу.")
    return row


def observation_view(db, row, epoch: int) -> dict:
    reviews = [
        dict(r)
        for r in db.execute(
            (
                "SELECT rule_id,value,reason,updated_at FROM feedback WHERE "
                "observation_id=? AND epoch=?"
            ),
            (row["id"], epoch),
        )
    ]
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "epoch": row["epoch"],
        "result": json.loads(row["result"]),
        "feedback": reviews,
    }


def owned(db, observation_id: str, pid: str):
    row = db.execute(
        "SELECT * FROM observations WHERE id=? AND profile_id=?", (observation_id, pid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Наблюдение не найдено")
    return row


@router.get("/health")
def health():
    return {"status": "ok", "app": "animals", "stage": "ready"}


@router.get("/knowledge")
def get_knowledge():
    return knowledge()


@router.get("/workspace")
def workspace(pid: Profile):
    with database() as db:
        p = get_profile(db, pid)
        observations = []
        for row in db.execute(
            (
                "SELECT * FROM observations WHERE profile_id=? ORDER BY "
                "created_at DESC,id DESC"
            ),
            (pid,),
        ):
            result = json.loads(row["result"])
            top = next((c for c in result["candidates"] if c["supported"]), None)
            observations.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "species": row["species"],
                    "status": result["status"],
                    "title": top["title"]
                    if top and result["status"] != "insufficient"
                    else "Недостаточно данных",
                    "score": top["score"]
                    if top and result["status"] != "insufficient"
                    else None,
                    "input": json.loads(row["input"]),
                }
            )
        return {"observations": observations, "adaptation": adaptation(db, p)}


class ObservationInput(BaseModel):
    client_key: str = Field(min_length=8, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    species: Literal["cat", "dog", "rabbit"]
    signals: list[str] = Field(default_factory=list, max_length=12)
    contexts: list[str] = Field(default_factory=list, max_length=7)
    note: str = Field(default="", max_length=1500)

    @model_validator(mode="after")
    def validate_species_data(self):
        kb = knowledge()
        species = next(s for s in kb["species"] if s["id"] == self.species)
        allowed_signals = {s["id"] for s in species["signals"]}
        allowed_contexts = {c["id"] for c in kb["contexts"]}
        if not set(self.signals) <= allowed_signals:
            raise ValueError("Выберите признаки именно этого вида животного")
        if not set(self.contexts) <= allowed_contexts:
            raise ValueError("Неизвестный контекст")
        if len(set(self.signals)) != len(self.signals) or len(
            set(self.contexts)
        ) != len(self.contexts):
            raise ValueError("Признаки и контексты не должны повторяться")
        self.note = self.note.strip()
        return self


@router.post("/observations", status_code=201)
def create_observation(data: ObservationInput, pid: Profile):
    payload = data.model_dump(exclude={"client_key"})
    payload["signals"] = sorted(payload["signals"])
    payload["contexts"] = sorted(payload["contexts"])
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        p = get_profile(db, pid)
        existing = db.execute(
            "SELECT * FROM observations WHERE profile_id=? AND client_key=?",
            (pid, data.client_key),
        ).fetchone()
        if existing:
            if json.loads(existing["input"]) != payload:
                raise HTTPException(
                    409, "Ключ отправки уже использован для другого наблюдения"
                )
            return observation_view(db, existing, p["epoch"])
        result = interpret(payload, offsets(db, pid, p["epoch"]))
        oid = identifier()
        db.execute(
            "INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?)",
            (
                oid,
                pid,
                data.client_key,
                data.species,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False),
                context_key(data.contexts),
                p["epoch"],
                now(),
            ),
        )
        return observation_view(db, owned(db, oid, pid), p["epoch"])


@router.get("/observations/{observation_id}")
def read_observation(observation_id: str, pid: Profile):
    with database() as db:
        return observation_view(
            db, owned(db, observation_id, pid), get_profile(db, pid)["epoch"]
        )


class FeedbackInput(BaseModel):
    rule_id: str = Field(min_length=1, max_length=100)
    value: StrictInt = Field(ge=-1, le=1)
    reason: str = Field(min_length=10, max_length=600)


@router.put("/observations/{observation_id}/feedback")
def feedback(observation_id: str, data: FeedbackInput, pid: Profile):
    reason = data.reason.strip()
    if len(reason) < 10:
        raise HTTPException(
            422, "Добавьте обоснование: что именно наблюдалось после сигнала"
        )
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = owned(db, observation_id, pid)
        result = json.loads(row["result"])
        candidate = next(
            (
                c
                for c in result["candidates"]
                if c["id"] == data.rule_id and c["supported"]
            ),
            None,
        )
        if not candidate or result["status"] == "insufficient":
            raise HTTPException(
                422, "Отзыв доступен только для гипотез с наблюдаемыми признаками"
            )
        p = get_profile(db, pid)
        stamp = now()
        db.execute(
            """INSERT INTO feedback VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(observation_id,rule_id,epoch) DO UPDATE SET
            value=excluded.value,reason=excluded.reason,updated_at=excluded.updated_at""",
            (
                observation_id,
                pid,
                data.rule_id,
                p["epoch"],
                data.value,
                reason,
                stamp,
                stamp,
            ),
        )
        return {
            "observation": observation_view(db, row, p["epoch"]),
            "adaptation": adaptation(db, p),
        }


@router.post("/adaptation/reset")
def reset_adaptation(pid: Profile):
    with database() as db:
        db.execute("UPDATE profiles SET epoch=epoch+1 WHERE id=?", (pid,))
        return adaptation(db, get_profile(db, pid))


@router.delete("/workspace")
def delete_workspace(pid: Profile):
    with database() as db:
        db.execute("DELETE FROM profiles WHERE id=?", (pid,))
    return {"ok": True}
