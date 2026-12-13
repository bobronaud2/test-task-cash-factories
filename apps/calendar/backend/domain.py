import hashlib
import json
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

TOPICS = {
    "science": "Наука и технологии",
    "culture": "Культура",
    "sport": "Спорт",
    "travel": "Путешествия",
    "economy": "Экономика",
    "world": "Мир",
    "society": "Общество",
    "lifestyle": "Образ жизни",
}

ZODIAC = [
    (120, "Водолей"),
    (219, "Рыбы"),
    (321, "Овен"),
    (420, "Телец"),
    (521, "Близнецы"),
    (621, "Рак"),
    (723, "Лев"),
    (823, "Дева"),
    (923, "Весы"),
    (1023, "Скорпион"),
    (1122, "Стрелец"),
    (1222, "Козерог"),
]


def today(timezone: str) -> date:
    return datetime.now(ZoneInfo(timezone)).date()


def zodiac(birthday: date) -> str:
    value = birthday.month * 100 + birthday.day
    result = "Козерог"
    for boundary, sign in ZODIAC:
        if value >= boundary:
            result = sign
    return result


def age(birthday: date, current: date) -> int:
    return (
        current.year
        - birthday.year
        - ((current.month, current.day) < (birthday.month, birthday.day))
    )


def profile_view(profile) -> dict:
    result = dict(profile)
    result.pop("token_hash")
    result.pop("id")
    birthday = (
        date.fromisoformat(profile["birth_date"]) if profile["birth_date"] else None
    )
    result["interests"] = json.loads(profile["interests"])
    result["age"] = age(birthday, today(profile["timezone"])) if birthday else None
    result["zodiac"] = zodiac(birthday) if birthday else None
    result["today"] = today(profile["timezone"]).isoformat()
    return result


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def adaptive_weights(rows) -> dict[str, float]:
    totals = dict.fromkeys(TOPICS, 0)
    for row in rows:
        totals[row["topic"]] += row["value"]
    return {key: max(-2, min(2, value * 0.5)) for key, value in totals.items()}


def rank_article(article, interests, weights, now: datetime) -> dict:
    result = dict(article)
    published = datetime.fromisoformat(article["published_at"])
    hours = (now - published).total_seconds() / 3600
    freshness = round(max(0, min(1, 1 - hours / 72)), 4)
    interest = 3 if article["topic"] in interests else 0
    learned = weights[article["topic"]]
    result["reason"] = {
        "interest": interest,
        "learned": learned,
        "freshness": freshness,
    }
    result["score"] = round(interest + learned + freshness, 4)
    return result


def utc_now() -> str:
    return datetime.now(UTC).isoformat()
