import json
import secrets
from datetime import date as Date
from typing import Annotated, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictBool, field_validator

from .content import daily_text, tarot_view
from .domain import TOPICS, profile_view, today, token_hash, utc_now, zodiac
from .feeds import adaptation, load_examples, news_view, refresh_sources
from .storage import database

COOKIE = "calendar_session"


def request_policy(request: Request, response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("origin")
    cross_site = request.headers.get("sec-fetch-site") not in (
        None,
        "same-origin",
        "none",
    )
    try:
        parsed = urlsplit(origin) if origin else None
        mismatched = parsed is not None and (
            parsed.netloc != request.headers.get("host")
            or parsed.scheme != request.url.scheme
        )
    except ValueError:
        mismatched = True
    if cross_site or mismatched:
        raise HTTPException(403, "Запрос должен исходить из этого приложения")


router = APIRouter(dependencies=[Depends(request_policy)])


class SessionInput(BaseModel):
    timezone: str = "Europe/Moscow"

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Неизвестный часовой пояс") from None
        return value


class ProfileInput(SessionInput):
    name: str = Field(min_length=1, max_length=60)
    birth_date: Date
    interests: list[str] = Field(min_length=1, max_length=8)

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Введите имя")
        return value

    @field_validator("interests")
    @classmethod
    def valid_interests(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value) or any(topic not in TOPICS for topic in value):
            raise ValueError("Выберите интересы из списка без повторений")
        return value


class HabitInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)

    @field_validator("title")
    @classmethod
    def nonempty_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Введите название привычки")
        return value


class EntryInput(BaseModel):
    completed: StrictBool


class FeedbackInput(BaseModel):
    value: Literal[-1, 0, 1]


def current_profile(request: Request) -> int:
    token = request.cookies.get(COOKIE, "")
    with database() as db:
        row = db.execute(
            "SELECT id FROM profiles WHERE token_hash=?", (token_hash(token),)
        ).fetchone()
    if row is None:
        raise HTTPException(401, "Сессия истекла. Обновите страницу.")
    return row["id"]


ProfileId = Annotated[int, Depends(current_profile)]


def get_profile(db, identifier: int):
    return db.execute("SELECT * FROM profiles WHERE id=?", (identifier,)).fetchone()


def validate_day(day: Date) -> None:
    if not Date(1900, 1, 1) <= day <= Date(2100, 12, 31):
        raise HTTPException(422, "Выберите дату между 1900 и 2100 годом")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "calendar", "stage": "ready"}


@router.post("/session")
def session(data: SessionInput, request: Request, response: Response):
    existing = request.cookies.get(COOKIE, "")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM profiles WHERE token_hash=?", (token_hash(existing),)
        ).fetchone()
        if row is None:
            token = secrets.token_urlsafe(32)
            cursor = db.execute(
                "INSERT INTO profiles(token_hash,timezone) VALUES (?,?)",
                (token_hash(token), data.timezone),
            )
            row = get_profile(db, cursor.lastrowid)
            response.set_cookie(
                COOKIE,
                token,
                max_age=31536000,
                httponly=True,
                samesite="lax",
                secure=request.url.scheme == "https",
                path="/api/calendar",
            )
        return profile_view(row)


@router.get("/profile")
def read_profile(identifier: ProfileId):
    with database() as db:
        return profile_view(get_profile(db, identifier))


@router.put("/profile")
def update_profile(data: ProfileInput, identifier: ProfileId):
    if not Date(1900, 1, 1) <= data.birth_date <= today(data.timezone):
        raise HTTPException(
            422, "Дата рождения должна быть от 1900 года до сегодняшнего дня"
        )
    with database() as db:
        db.execute(
            "UPDATE profiles SET name=?,birth_date=?,timezone=?,interests=? WHERE id=?",
            (
                data.name,
                data.birth_date.isoformat(),
                data.timezone,
                json.dumps(data.interests),
                identifier,
            ),
        )
        return profile_view(get_profile(db, identifier))


@router.get("/day")
def read_day(date: Date, identifier: ProfileId):
    validate_day(date)
    day = date.isoformat()
    with database() as db:
        profile = get_profile(db, identifier)
        habits = []
        for row in db.execute(
            (
                """
            SELECT h.*, e.day IS NOT NULL as completed
            FROM habits h
            LEFT JOIN entries e ON e.habit_id=h.id
            AND e.day=?
            WHERE h.profile_id=?
            AND h.created_on<=?
            AND (h.archived_on IS NULL OR h.archived_on>=?)
            ORDER BY h.id
            """
            ),
            (day, identifier, day, day),
        ):
            habits.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "completed": bool(row["completed"]),
                    "archived": row["archived_on"] is not None,
                    "writable": row["archived_on"] is None
                    and date <= today(profile["timezone"]),
                }
            )
        ritual = db.execute(
            "SELECT * FROM rituals WHERE profile_id=? AND day=?", (identifier, day)
        ).fetchone()
        birthday = profile["birth_date"]
        sign = zodiac(Date.fromisoformat(birthday)) if birthday else None
        return {
            "date": day,
            "habits": habits,
            "tarot": tarot_view(ritual["tarot"]) if ritual else None,
            "dice": ritual["dice"] if ritual else None,
            "rolls": ritual["rolls"] if ritual else 0,
            **daily_text(day, sign),
        }


@router.get("/history")
def history(month: str, identifier: ProfileId):
    try:
        start = Date.fromisoformat(month + "-01")
    except ValueError:
        raise HTTPException(422, "Укажите месяц в формате ГГГГ-ММ") from None
    validate_day(start)
    with database() as db:
        days = db.execute(
            (
                """
            SELECT e.day as date,count(*) as completed
            FROM entries e
            JOIN habits h ON h.id=e.habit_id
            WHERE h.profile_id=?
            AND substr(e.day,1,7)=?
            GROUP BY e.day
            ORDER BY e.day
            """
            ),
            (identifier, month),
        ).fetchall()
        archived = db.execute(
            (
                """
            SELECT id,title,created_on,archived_on
            FROM habits
            WHERE profile_id=?
            AND archived_on IS NOT NULL
            ORDER BY id DESC
            """
            ),
            (identifier,),
        ).fetchall()
        return {
            "days": [dict(row) for row in days],
            "archived": [dict(row) for row in archived],
        }


@router.post("/habits", status_code=201)
def create_habit(data: HabitInput, identifier: ProfileId):
    with database() as db:
        profile = get_profile(db, identifier)
        cursor = db.execute(
            "INSERT INTO habits(profile_id,title,created_on) VALUES (?,?,?)",
            (identifier, data.title, today(profile["timezone"]).isoformat()),
        )
        return {"id": cursor.lastrowid, "title": data.title}


def owned_habit(db, identifier: int, habit_id: int):
    row = db.execute(
        "SELECT * FROM habits WHERE id=? AND profile_id=?", (habit_id, identifier)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Привычка не найдена")
    if row["archived_on"] is not None:
        raise HTTPException(
            409, "Привычка в архиве: её история доступна только для чтения"
        )
    return row


@router.put("/habits/{habit_id}")
def rename_habit(habit_id: int, data: HabitInput, identifier: ProfileId):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        owned_habit(db, identifier, habit_id)
        db.execute("UPDATE habits SET title=? WHERE id=?", (data.title, habit_id))
    return {"ok": True}


@router.delete("/habits/{habit_id}")
def archive_habit(habit_id: int, identifier: ProfileId):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        owned_habit(db, identifier, habit_id)
        profile = get_profile(db, identifier)
        db.execute(
            "UPDATE habits SET archived_on=? WHERE id=?",
            (today(profile["timezone"]).isoformat(), habit_id),
        )
    return {"ok": True}


@router.put("/habits/{habit_id}/entries/{day}")
def mark_habit(habit_id: int, day: Date, data: EntryInput, identifier: ProfileId):
    validate_day(day)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        habit = owned_habit(db, identifier, habit_id)
        profile = get_profile(db, identifier)
        if (
            not Date.fromisoformat(habit["created_on"])
            <= day
            <= today(profile["timezone"])
        ):
            raise HTTPException(
                422, "Отметка доступна с даты создания привычки до сегодняшнего дня"
            )
        if data.completed:
            db.execute(
                "INSERT OR IGNORE INTO entries(habit_id,day) VALUES (?,?)",
                (habit_id, day.isoformat()),
            )
        else:
            db.execute(
                "DELETE FROM entries WHERE habit_id=? AND day=?",
                (habit_id, day.isoformat()),
            )
    return {"ok": True}


@router.post("/rituals/{day}/{kind}")
def reveal(day: Date, kind: Literal["tarot", "dice"], identifier: ProfileId):
    validate_day(day)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "INSERT OR IGNORE INTO rituals(profile_id,day) VALUES (?,?)",
            (identifier, day.isoformat()),
        )
        if kind == "tarot":
            db.execute(
                (
                    "UPDATE rituals SET tarot=? WHERE profile_id=? AND day=? AND "
                    "tarot IS NULL"
                ),
                (secrets.randbelow(22), identifier, day.isoformat()),
            )
        else:
            db.execute(
                "UPDATE rituals SET dice=?,rolls=rolls+1 WHERE profile_id=? AND day=?",
                (secrets.randbelow(6) + 1, identifier, day.isoformat()),
            )
    return read_day(day, identifier)


@router.get("/news")
async def news(identifier: ProfileId, mode: Literal["live", "examples"] = "live"):
    if mode == "examples":
        load_examples()
    else:
        await refresh_sources()
    with database() as db:
        return news_view(db, get_profile(db, identifier), mode)


@router.post("/news/refresh")
async def refresh_news(identifier: ProfileId):
    await refresh_sources(force=True)
    with database() as db:
        return news_view(db, get_profile(db, identifier), "live")


@router.put("/news/{article_id}/feedback")
def rate_article(article_id: str, data: FeedbackInput, identifier: ProfileId):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        article = db.execute(
            "SELECT * FROM articles WHERE id=?", (article_id,)
        ).fetchone()
        if article is None:
            raise HTTPException(404, "Новость не найдена")
        profile = get_profile(db, identifier)
        db.execute(
            (
                """
            INSERT INTO feedback(profile_id,article_id,epoch,value,updated_at)
            VALUES (?,?,?,?,?) ON CONFLICT(profile_id,article_id,epoch) DO UPDATE
            SET value=excluded.value,updated_at=excluded.updated_at
            """
            ),
            (identifier, article_id, profile["epoch"], data.value, utc_now()),
        )
        return news_view(db, profile, article["mode"])


@router.get("/adaptation")
def read_adaptation(identifier: ProfileId):
    with database() as db:
        return adaptation(db, get_profile(db, identifier))


@router.post("/adaptation/reset")
def reset_adaptation(identifier: ProfileId):
    with database() as db:
        db.execute("UPDATE profiles SET epoch=epoch+1 WHERE id=?", (identifier,))
        return adaptation(db, get_profile(db, identifier))
