import asyncio
import hashlib
import html
import json
import re
import ssl
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx

from .domain import TOPICS, adaptive_weights, rank_article
from .storage import database

SOURCES = {
    "lenta": {"name": "Лента.ру", "url": "https://lenta.ru/rss", "domain": "lenta.ru"},
    "tass": {"name": "ТАСС", "url": "https://tass.ru/rss/v2.xml", "domain": "tass.ru"},
    "nplus1": {"name": "N+1", "url": "https://nplus1.ru/rss", "domain": "nplus1.ru"},
}

CATEGORY_RULES = [
    ("science", ("наук", "технолог", "интернет", "космос")),
    ("culture", ("культур", "кино", "театр", "литератур", "музык")),
    (
        "sport",
        ("спорт", "футбол", "хоккей", "баскетбол", "нба", "кхл", "олимп", "сборн"),
    ),
    ("travel", ("путешеств", "туризм")),
    ("economy", ("эконом", "бизнес", "финанс")),
    ("lifestyle", ("забота о себе", "ценност", "из жизни", "среда обитания", "авто")),
    ("world", ("мир", "бывший ссср")),
]


def classify(source: str, categories: list[str]) -> str:
    if source == "nplus1":
        return "science"
    text = " ".join(categories).casefold()
    for topic, fragments in CATEGORY_RULES:
        if any(fragment in text for fragment in fragments):
            return topic
    return "society"


def parse_feed(source: str, data: bytes) -> list[dict]:
    if (
        b"\x00" in data
        or len(data) > 2_000_000
        or re.search(rb"<!\s*(DOCTYPE|ENTITY)", data, re.I)
    ):
        raise ValueError("Неподдерживаемый формат источника")
    root = ElementTree.fromstring(data)
    articles = {}
    domain = SOURCES[source]["domain"]
    for item in root.findall(".//item")[:200]:
        title = re.sub(
            r"<[^>]*>", "", html.unescape(item.findtext("title", ""))
        ).strip()
        url = item.findtext("link", "").strip()
        try:
            parsed = urlsplit(url)
            host = parsed.hostname or ""
        except ValueError:
            continue
        if (
            not title
            or parsed.scheme not in ("http", "https")
            or parsed.username
            or parsed.password
            or not (host == domain or host.endswith("." + domain))
        ):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", ""))
            if published.tzinfo is None:
                continue
        except (ValueError, TypeError, IndexError):
            continue
        identifier = hashlib.sha256(url.encode()).hexdigest()[:24]
        categories = [node.text or "" for node in item.findall("category")]
        articles[identifier] = {
            "id": identifier,
            "source": source,
            "title": title[:500],
            "url": url,
            "topic": classify(source, categories),
            "published_at": published.astimezone(UTC).isoformat(),
            "mode": "live",
        }
    if not articles:
        raise ValueError("Источник не вернул подходящих новостей")
    return list(articles.values())


def save_articles(db, articles: list[dict]) -> None:
    db.executemany(
        """
            INSERT INTO articles(id, source, title, url, topic, published_at,
            mode)
            VALUES (:id, :source, :title, :url, :topic, :published_at, :mode) ON
            CONFLICT(id) DO UPDATE SET title=excluded.title, topic=excluded.topic,
            published_at=excluded.published_at
            """,
        articles,
    )


async def fetch_source(client: httpx.AsyncClient, source: str) -> None:
    try:
        async with client.stream("GET", SOURCES[source]["url"]) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > 2_000_000:
                    raise ValueError("Слишком большой ответ источника")
        articles = parse_feed(source, bytes(data))
    except (httpx.HTTPError, ValueError, ElementTree.ParseError):
        with database() as db:
            db.execute(
                "UPDATE sources SET error=? WHERE id=?",
                (
                    "Не удалось загрузить источник. Сохранённые новости доступны.",
                    source,
                ),
            )
        return
    with database() as db:
        save_articles(db, articles)
        db.execute(
            "UPDATE sources SET success_at=?, error=NULL WHERE id=?",
            (time.time(), source),
        )


async def refresh_sources(force: bool = False) -> None:
    now = time.time()
    pending = []
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        for source in SOURCES:
            db.execute("INSERT OR IGNORE INTO sources(id) VALUES (?)", (source,))
            row = db.execute("SELECT * FROM sources WHERE id=?", (source,)).fetchone()
            interval = 60 if force else 900
            if now - row["last_attempt"] >= interval:
                pending.append(source)
                db.execute(
                    "UPDATE sources SET last_attempt=? WHERE id=?", (now, source)
                )
    if pending:
        async with httpx.AsyncClient(
            verify=ssl.create_default_context(),
            timeout=httpx.Timeout(10, connect=5),
            headers={"User-Agent": "FiveIdeas/1.0 RSS reader"},
            follow_redirects=False,
        ) as client:
            await asyncio.gather(*(fetch_source(client, source) for source in pending))


def example_articles() -> list[dict]:
    return json.loads(
        (Path(__file__).parent / "fixtures" / "examples.json").read_text()
    )


def load_examples() -> None:
    with database() as db:
        save_articles(db, example_articles())


def adaptation(db, profile) -> dict:
    rows = db.execute(
        """
            SELECT a.topic, f.value, f.updated_at, a.title
            FROM feedback f
            JOIN articles a ON a.id=f.article_id
            WHERE f.profile_id=?
            AND f.epoch=?
            ORDER BY f.updated_at DESC
            """,
        (profile["id"], profile["epoch"]),
    ).fetchall()
    archived = db.execute(
        "SELECT count(*) FROM feedback WHERE profile_id=? AND epoch<? AND value!=0",
        (profile["id"], profile["epoch"]),
    ).fetchone()[0]
    return {
        "epoch": profile["epoch"],
        "weights": adaptive_weights(rows),
        "active_count": sum(row["value"] != 0 for row in rows),
        "archived_count": archived,
        "recent": [dict(row) for row in rows[:8]],
        "topics": TOPICS,
    }


def news_view(db, profile, mode: str) -> dict:
    state = adaptation(db, profile)
    interests = json.loads(profile["interests"])
    now = datetime.now(UTC)
    example_ids = (
        {item["id"] for item in example_articles()} if mode == "examples" else set()
    )
    articles = [
        rank_article(row, interests, state["weights"], now)
        for row in db.execute(
            """
            SELECT a.*, coalesce(f.value, 0) as feedback
            FROM articles a
            LEFT JOIN feedback f ON a.id=f.article_id
            AND f.profile_id=?
            AND f.epoch=?
            WHERE a.mode=?
            ORDER BY published_at DESC LIMIT 200
            """,
            (profile["id"], profile["epoch"], mode),
        )
        if mode == "live" or row["id"] in example_ids
    ]
    articles.sort(
        key=lambda item: (
            -item["score"],
            -datetime.fromisoformat(item["published_at"]).timestamp(),
            item["id"],
        )
    )
    statuses = []
    for source, metadata in SOURCES.items():
        row = db.execute("SELECT * FROM sources WHERE id=?", (source,)).fetchone()
        timestamp = row["success_at"] if row else None
        statuses.append(
            {
                "id": source,
                "name": metadata["name"],
                "url": metadata["url"],
                "updated_at": datetime.fromtimestamp(timestamp, UTC).isoformat()
                if timestamp
                else None,
                "error": row["error"] if row else None,
                "stale": timestamp is None or time.time() - timestamp > 900,
                "retry_after": max(0, int(60 - (time.time() - row["last_attempt"])))
                if row
                else 0,
            }
        )
    return {
        "articles": articles[:40],
        "adaptation": state,
        "sources": statuses,
        "mode": mode,
    }
