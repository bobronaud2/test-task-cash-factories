import asyncio
import html
import json
import re
import ssl
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

from .domain import now
from .storage import database

WIKI = "https://ru.wikipedia.org/w/api.php"
DATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
ANALYTICS = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top"
HEADERS = {"User-Agent": "FiveIdeasQuizFactory/1.0 (educational quiz editor)"}
PROPERTIES = {
    "P17": "Страна",
    "P19": "Место рождения",
    "P27": "Гражданство",
    "P57": "Режиссёр",
    "P50": "Автор",
    "P170": "Создатель",
    "P176": "Производитель",
    "P178": "Разработчик",
    "P36": "Столица",
    "P30": "Континент",
    "P495": "Страна происхождения",
}


def clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()[:1000]


def safe_url(value: str, domains: tuple[str, ...]) -> bool:
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and not parsed.username
            and not parsed.password
            and parsed.hostname in domains
        )
    except ValueError:
        return False


async def fetch(client: httpx.AsyncClient, url: str, **params) -> dict:
    async with client.stream("GET", url, params=params) as response:
        response.raise_for_status()
        data = bytearray()
        async for part in response.aiter_bytes():
            data.extend(part)
            if len(data) > 5_000_000:
                raise ValueError("Источник вернул слишком большой ответ")
    result = json.loads(data)
    if "error" in result:
        raise ValueError("Источник не смог обработать запрос")
    return result


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers=HEADERS,
        verify=ssl.create_default_context(),
        timeout=httpx.Timeout(20, connect=5),
        follow_redirects=False,
    )


def examples() -> dict:
    return json.loads((Path(__file__).parent / "fixtures/examples.json").read_text())


def load_examples() -> None:
    fixture = examples()
    with database() as db:
        for topic in fixture["topics"]:
            material = fixture["materials"][topic["id"]]
            db.execute(
                """INSERT OR IGNORE INTO topics(id,mode,payload,materials,prepared_at)
                VALUES(?,?,?,?,?)""",
                (
                    topic["id"],
                    "examples",
                    json.dumps(topic, ensure_ascii=False),
                    json.dumps(material, ensure_ascii=False),
                    material["fetched_at"],
                ),
            )


async def refresh_topics() -> None:
    stamp = time.time()
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute("SELECT * FROM source_state").fetchone()
        if stamp - state["attempted_at"] < 60:
            return
        db.execute("UPDATE source_state SET attempted_at=?", (stamp,))
    try:
        async with asyncio.timeout(45), client() as http:
            articles = None
            for offset in range(1, 8):
                day = datetime.now(UTC).date() - timedelta(days=offset)
                url = f"{ANALYTICS}/ru.wikipedia/all-access/{day:%Y/%m/%d}"
                try:
                    data = await fetch(http, url)
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 404:
                        continue
                    raise
                articles = data["items"][0]["articles"]
                break
            if not articles:
                raise ValueError("Суточный рейтинг пока недоступен")
            topics = []
            for article in articles:
                title = article["article"].replace("_", " ")
                if ":" in title or title in ("Заглавная страница", "-", "Поиск"):
                    continue
                topics.append(
                    {
                        "id": f"live-{quote(article['article'], safe='')}",
                        "title": title,
                        "views": article["views"],
                        "rank": article["rank"],
                        "period": day.isoformat(),
                        "mode": "live",
                        "url": "https://ru.wikipedia.org/wiki/"
                        + quote(article["article"]),
                        "metric_url": url,
                    }
                )
                if len(topics) == 24:
                    break
        with database() as db:
            for topic in topics:
                db.execute(
                    """INSERT INTO topics(id,mode,payload) VALUES(?,?,?)
                    ON CONFLICT(id) DO UPDATE SET payload=excluded.payload""",
                    (topic["id"], "live", json.dumps(topic, ensure_ascii=False)),
                )
            db.execute("UPDATE source_state SET refreshed_at=?,error=NULL", (stamp,))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, TimeoutError):
        with database() as db:
            db.execute(
                "UPDATE source_state SET error=?",
                ("Не удалось обновить рейтинг. Повторите или откройте примеры.",),
            )


async def entities(
    http: httpx.AsyncClient, ids: list[str], claims: bool = True
) -> dict:
    if not ids:
        return {}
    result = await fetch(
        http,
        DATA,
        action="wbgetentities",
        ids="|".join(ids[:50]),
        props="labels|descriptions|sitelinks" + ("|claims" if claims else ""),
        languages="ru",
        sitefilter="ruwiki",
        format="json",
    )
    return result.get("entities", {})


def label(entity: dict) -> str:
    return entity.get("labels", {}).get("ru", {}).get("value", "")


def claim_ids(entity: dict, prop: str) -> list[str]:
    return list(
        dict.fromkeys(
            claim["mainsnak"]["datavalue"]["value"]["id"]
            for claim in entity.get("claims", {}).get(prop, [])
            if claim.get("rank") != "deprecated"
            and not claim.get("qualifiers")
            and claim.get("mainsnak", {}).get("datatype") == "wikibase-item"
            and "datavalue" in claim["mainsnak"]
        )
    )


async def media(http: httpx.AsyncClient, filename: str) -> dict | None:
    result = await fetch(
        http,
        COMMONS,
        action="query",
        titles="File:" + filename,
        prop="imageinfo",
        iiprop="url|extmetadata",
        iiurlwidth=700,
        format="json",
    )
    for page in result.get("query", {}).get("pages", {}).values():
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = clean(meta.get("LicenseShortName", {}).get("value", ""))
        license_url = meta.get("LicenseUrl", {}).get("value", "")
        if license_url.startswith("//"):
            license_url = "https:" + license_url
        author = clean(meta.get("Artist", {}).get("value", ""))
        image_url = info.get("thumburl", info.get("url", ""))
        if (
            safe_url(image_url, ("upload.wikimedia.org",))
            and license_name
            and author
            and safe_url(
                license_url,
                ("creativecommons.org", "www.gnu.org", "commons.wikimedia.org"),
            )
        ):
            return {
                "url": image_url,
                "page_url": "https://commons.wikimedia.org/wiki/File:"
                + quote(filename),
                "author": author,
                "license": license_name,
                "license_url": license_url,
            }
    return None


async def prepare(topic: dict) -> dict:
    async with client() as http:
        # Related pages come only from the chosen article, never arbitrary URLs.
        first = await fetch(
            http,
            WIKI,
            action="query",
            titles=topic["title"],
            prop="links|pageprops|extracts",
            plnamespace=0,
            pllimit=100,
            explaintext=1,
            exintro=1,
            redirects=1,
            format="json",
        )
        pages = first.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), None)
        if not page or "missing" in page:
            raise ValueError("Статья недоступна")
        lead = await fetch(
            http,
            WIKI,
            action="parse",
            page=page["title"],
            prop="links",
            section=0,
            format="json",
        )
        lead_titles = [
            p["*"] for p in lead.get("parse", {}).get("links", []) if p.get("ns") == 0
        ]
        all_titles = [*lead_titles, *[p["title"] for p in page.get("links", [])]]
        titles = list(
            dict.fromkeys(
                [
                    page["title"],
                    *[t for t in all_titles if not re.match(r"^[0-9]|^[IVX]+ век", t)],
                ]
            )
        )[:40]
        related = await fetch(
            http,
            WIKI,
            action="query",
            titles="|".join(titles),
            prop="pageprops",
            redirects=1,
            format="json",
        )
        page_items = {
            p["title"]: p["pageprops"]["wikibase_item"]
            for p in related.get("query", {}).get("pages", {}).values()
            if p.get("pageprops", {}).get("wikibase_item")
        }
        normalized = {
            p["from"]: p["to"] for p in related.get("query", {}).get("normalized", [])
        }
        redirects = {
            p["from"]: p["to"] for p in related.get("query", {}).get("redirects", [])
        }
        ids = []
        for title in titles:
            title = normalized.get(title, title)
            title = redirects.get(title, title)
            if title in page_items and page_items[title] not in ids:
                ids.append(page_items[title])
        items = {}
        for start in range(0, len(ids), 10):
            items.update(await entities(http, ids[start : start + 10]))
        usable = [
            e
            for e in (items[qid] for qid in ids if qid in items)
            if label(e) and e.get("descriptions", {}).get("ru", {}).get("value")
        ]
        descriptions = list(
            dict.fromkeys(e["descriptions"]["ru"]["value"] for e in usable)
        )
        candidates = []
        for entity in usable:
            title = label(entity)
            desc = entity["descriptions"]["ru"]["value"]
            alternatives = [v for v in descriptions if v.casefold() != desc.casefold()]
            if len(alternatives) < 4:
                continue
            source = {
                "title": title + " · описание Wikidata",
                "url": f"https://www.wikidata.org/wiki/{entity['id']}",
                "excerpt": desc,
            }
            candidates.append(
                {
                    "id": entity["id"] + "-description",
                    "fact_id": entity["id"] + ":description:ru",
                    "kind": "text",
                    "prompt": f"Какое описание Wikidata относится к «{title}»?",
                    "answer": desc,
                    "alternatives": alternatives,
                    "explanation": f"В русском описании «{title}» указано: {desc}.",
                    "sources": [source],
                    "media": None,
                }
            )
        value_ids = list(
            dict.fromkeys(
                value
                for entity in usable[:15]
                for prop in PROPERTIES
                for value in claim_ids(entity, prop)
            )
        )[:50]
        values = await entities(http, value_ids, claims=False)
        for entity in usable[:15]:
            for prop, name in PROPERTIES.items():
                actual = claim_ids(entity, prop)
                answers = [label(values[v]) for v in actual if v in values]
                pool = list(
                    dict.fromkeys(
                        label(values[v])
                        for other in usable
                        for v in claim_ids(other, prop)
                        if v in values and v not in actual and label(values[v])
                    )
                )
                if not answers or len(pool) < 4:
                    continue
                candidates.append(
                    {
                        "id": entity["id"] + prop,
                        "fact_id": entity["id"] + ":" + prop,
                        "kind": "text",
                        "prompt": (
                            f"Что из перечисленного указано в свойстве «{name}» "
                            f"для «{label(entity)}» в Wikidata?"
                        ),
                        "answer": answers[0],
                        "alternatives": [p for p in pool if p not in answers],
                        "explanation": f"{name}: {', '.join(answers)}.",
                        "sources": [
                            {
                                "title": label(entity) + " · " + name,
                                "url": f"https://www.wikidata.org/wiki/{entity['id']}#{prop}",
                                "excerpt": ", ".join(answers),
                            }
                        ],
                        "media": None,
                    }
                )
        semaphore = asyncio.Semaphore(3)

        async def image_for(entity):
            async with semaphore:
                claims = entity.get("claims", {}).get("P18", [])
                for claim in claims[:1]:
                    value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
                    if isinstance(value, str):
                        try:
                            return entity, await media(http, value)
                        except (httpx.HTTPError, ValueError, KeyError, TypeError):
                            pass
                return entity, None

        pictured = [e for e in usable if e.get("claims", {}).get("P18")][:12]
        pictures = await asyncio.gather(*(image_for(e) for e in pictured))
        names = list(dict.fromkeys(label(e) for e in usable))
        for entity, picture in pictures:
            if not picture or len(names) < 5:
                continue
            title = label(entity)
            candidates.append(
                {
                    "id": entity["id"] + "-image",
                    "fact_id": entity["id"] + ":P18",
                    "kind": "image",
                    "prompt": "Какому объекту соответствует изображение в Wikidata?",
                    "answer": title,
                    "alternatives": [v for v in names if v != title],
                    "explanation": f"Изображение указано у «{title}» в свойстве P18.",
                    "sources": [
                        {
                            "title": title + " · изображение P18",
                            "url": f"https://www.wikidata.org/wiki/{entity['id']}#P18",
                            "excerpt": title,
                        }
                    ],
                    "media": picture,
                }
            )
        return {
            "title": topic["title"],
            "fetched_at": now(),
            "mode": "live",
            "article": {
                "title": page["title"],
                "url": topic["url"],
                "excerpt": clean(page.get("extract", ""))[:700],
            },
            "candidates": candidates,
        }
