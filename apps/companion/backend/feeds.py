import asyncio
import hashlib
import html
import json
import re
import ssl
import time
from datetime import UTC
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx

from .storage import database

SOURCE = {
    "name": "Лента.ру · Россия",
    "url": "https://lenta.ru/rss",
    "scope": "Россия — страна персонажа",
}


def clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", value)).strip()


def parse_feed(payload: bytes) -> list[dict]:
    if (
        len(payload) > 2_000_000
        or b"\x00" in payload
        or re.search(rb"<!\s*(DOCTYPE|ENTITY)", payload, re.I)
    ):
        raise ValueError("Неподдерживаемая RSS-лента")
    root = ElementTree.fromstring(payload)
    articles = {}
    for item in root.findall(".//item")[:200]:
        title = clean(item.findtext("title", ""))[:300]
        description = clean(item.findtext("description", ""))[:450]
        categories = [clean(n.text or "") for n in item.findall("category")]
        if "Россия" not in categories and not re.search(
            r"Росси|Петербург|Эрмитаж", title + " " + description
        ):
            continue
        url = item.findtext("link", "").strip()
        try:
            parsed = urlsplit(url)
            published = parsedate_to_datetime(item.findtext("pubDate", ""))
        except (ValueError, TypeError, IndexError):
            continue
        if (
            not title
            or parsed.scheme != "https"
            or parsed.hostname != "lenta.ru"
            or parsed.username
            or parsed.password
            or published.tzinfo is None
        ):
            continue
        aid = hashlib.sha256(url.encode()).hexdigest()[:24]
        articles[aid] = {
            "id": aid,
            "title": title,
            "url": url,
            "description": description,
            "published_at": published.astimezone(UTC).isoformat(),
            "mode": "live",
        }
    if not articles:
        raise ValueError("В ленте нет подходящих новостей страны")
    return list(articles.values())


def save_articles(db, articles: list[dict]):
    db.executemany(
        """INSERT INTO articles VALUES(:id,:title,:url,:description,:published_at,:mode)
        ON CONFLICT(id) DO NOTHING""",
        articles,
    )


def load_examples():
    rows = json.loads((Path(__file__).parent / "fixtures/news.json").read_text())
    with database() as db:
        save_articles(db, rows)


async def refresh_news():
    stamp = time.time()
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute("SELECT * FROM source_state").fetchone()
        if stamp - state["attempted_at"] < 60:
            return
        db.execute("UPDATE source_state SET attempted_at=?", (stamp,))
    try:
        async with (
            asyncio.timeout(18),
            httpx.AsyncClient(
                verify=ssl.create_default_context(),
                timeout=httpx.Timeout(12, connect=5),
                headers={"User-Agent": "FiveIdeasCompanion/1.0 RSS reader"},
                follow_redirects=False,
            ) as http,
        ):
            async with http.stream("GET", SOURCE["url"]) as response:
                response.raise_for_status()
                data = bytearray()
                async for part in response.aiter_bytes():
                    data.extend(part)
                    if len(data) > 2_000_000:
                        raise ValueError("Слишком большая RSS-лента")
        articles = parse_feed(bytes(data))
        with database() as db:
            save_articles(db, articles)
            db.execute("UPDATE source_state SET success_at=?,error=NULL", (stamp,))
    except (httpx.HTTPError, ValueError, ElementTree.ParseError, TimeoutError):
        with database() as db:
            db.execute(
                "UPDATE source_state SET error=?",
                (
                    (
                        "Не удалось загрузить новости. Сохранённые материалы доступны; "
                        "повторите позже."
                    ),
                ),
            )


def news_view(mode: str):
    if mode == "examples":
        load_examples()
    with database() as db:
        articles = [
            dict(r)
            for r in db.execute(
                (
                    "SELECT * FROM articles WHERE mode=? ORDER BY published_at DESC,id"
                    " LIMIT 12"
                ),
                (mode,),
            )
        ]
        state = dict(db.execute("SELECT * FROM source_state").fetchone())
    return {"articles": articles, "source": {**SOURCE, **state}, "mode": mode}
