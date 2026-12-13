import tempfile
import unittest
from datetime import UTC, date, datetime
from unittest.mock import patch
from xml.etree import ElementTree

import httpx
from httpx import ASGITransport, AsyncClient

from apps.calendar.backend.content import daily_text
from apps.calendar.backend.domain import (
    adaptive_weights,
    age,
    rank_article,
    today,
    zodiac,
)
from apps.calendar.backend.feeds import parse_feed, refresh_sources, save_articles
from apps.calendar.backend.storage import database
from backend.main import create_app


def rss(url="https://lenta.ru/news/test/", category="Спорт"):
    return f"""<rss><channel><item><title>Пример новости</title><link>{url}</link>
    <category>{category}</category><pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate>
    </item></channel></rss>""".encode()


class DomainTests(unittest.TestCase):
    def test_age_birthday_and_leap_day(self):
        self.assertEqual(age(date(2000, 2, 29), date(2025, 2, 28)), 24)
        self.assertEqual(age(date(2000, 2, 29), date(2025, 3, 1)), 25)
        self.assertEqual(age(date(2000, 12, 13), date(2026, 12, 13)), 26)

    def test_zodiac_boundaries(self):
        for before, after, first, second in [
            (date(2000, 1, 19), date(2000, 1, 20), "Козерог", "Водолей"),
            (date(2000, 3, 20), date(2000, 3, 21), "Рыбы", "Овен"),
            (date(2000, 12, 21), date(2000, 12, 22), "Стрелец", "Козерог"),
        ]:
            with self.subTest(after=after):
                self.assertEqual(zodiac(before), first)
                self.assertEqual(zodiac(after), second)

    def test_local_day_uses_profile_timezone(self):
        with patch("apps.calendar.backend.domain.datetime") as clock:
            clock.now.side_effect = lambda zone: datetime(
                2026, 12, 13, 0, 30, tzinfo=UTC
            ).astimezone(zone)
            self.assertEqual(today("America/Los_Angeles"), date(2026, 12, 12))
            self.assertEqual(today("Asia/Tokyo"), date(2026, 12, 13))

    def test_adaptation_saturation_and_replacement(self):
        rows = [{"topic": "science", "value": 1} for _ in range(6)]
        self.assertEqual(adaptive_weights(rows)["science"], 2)
        self.assertEqual(adaptive_weights(rows[:-1])["science"], 2)
        rows[0]["value"] = -1
        self.assertEqual(adaptive_weights(rows)["science"], 2)
        self.assertEqual(
            adaptive_weights([{"topic": "science", "value": -1}] * 9)["science"], -2
        )

    def test_score_explains_every_term(self):
        article = {"topic": "science", "published_at": "2026-12-12T00:00:00+00:00"}
        result = rank_article(
            article,
            ["science"],
            {"science": 0.5},
            datetime(2026, 12, 13, 12, tzinfo=UTC),
        )
        self.assertEqual(
            result["reason"], {"interest": 3, "learned": 0.5, "freshness": 0.5}
        )
        self.assertEqual(result["score"], 4)
        self.assertEqual(
            rank_article(article, [], {"science": 0}, datetime(2027, 1, 1, tzinfo=UTC))[
                "score"
            ],
            0,
        )

    def test_entertainment_is_reproducible(self):
        self.assertEqual(
            daily_text("2026-12-13", "Рыбы"), daily_text("2026-12-13", "Рыбы")
        )

    def test_rss_deduplicates_and_preserves_dates(self):
        data = rss().replace(
            b"</channel>",
            rss().split(b"<channel>")[1].split(b"</channel>")[0] + b"</channel>",
        )
        result = parse_feed("lenta", data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["topic"], "sport")
        self.assertEqual(result[0]["published_at"], "2026-12-13T10:00:00+00:00")
        self.assertEqual(
            parse_feed("nplus1", rss("https://nplus1.ru/news/test/"))[0]["topic"],
            "science",
        )

    def test_rss_rejects_unsafe_or_invalid_payloads(self):
        invalid = [
            b"<!DOCTYPE rss><rss />",
            b"x" * 2_000_001,
            rss("javascript:alert(1)"),
            rss("https://lenta.ru.evil.test/path"),
            rss("https://user:pass@lenta.ru/news/"),
            rss().replace(b"Sun, 13 Dec 2026 10:00:00 GMT", b"unknown"),
        ]
        for payload in invalid:
            with self.subTest(payload=payload[:50]), self.assertRaises(ValueError):
                parse_feed("lenta", payload)
        with self.assertRaises(ElementTree.ParseError):
            parse_feed("lenta", b"<broken")


class CalendarApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict("os.environ", {"DATA_DIR": self.directory.name})
        self.environment.start()
        self.client = AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        )
        await self.client.post(
            "/api/calendar/session", json={"timezone": "Europe/Moscow"}
        )
        self.current = date(2026, 12, 13)
        self.clock = patch(
            "apps.calendar.backend.router.today", return_value=self.current
        )
        self.clock.start()

    async def asyncTearDown(self):
        await self.client.aclose()
        self.clock.stop()
        self.environment.stop()
        self.directory.cleanup()

    async def save_profile(self, **changes):
        data = {
            "name": "Тест",
            "birth_date": "2000-02-29",
            "timezone": "Europe/Moscow",
            "interests": ["science", "sport"],
        }
        return await self.client.put("/api/calendar/profile", json=data | changes)

    async def new_habit(self):
        response = await self.client.post(
            "/api/calendar/habits", json={"title": "Читать 15 минут"}
        )
        self.assertEqual(response.status_code, 201)
        return response.json()["id"]

    async def test_health_declares_ready(self):
        response = await self.client.get("/api/calendar/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["stage"], "ready")
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_cookie_and_idempotent_session(self):
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM profiles").fetchone()[0], 1
            )
            stored = db.execute("SELECT token_hash FROM profiles").fetchone()[0]
        self.assertNotEqual(stored, self.client.cookies.get("calendar_session"))
        response = await self.client.post(
            "/api/calendar/session", json={"timezone": "Asia/Tokyo"}
        )
        self.assertEqual(response.json()["timezone"], "Europe/Moscow")
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM profiles").fetchone()[0], 1
            )
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="https://test"
        ) as secure:
            response = await secure.post("/api/calendar/session", json={})
            cookie = response.headers["set-cookie"]
            for attribute in [
                "HttpOnly",
                "Secure",
                "SameSite=lax",
                "Path=/api/calendar",
            ]:
                self.assertIn(attribute, cookie)

    async def test_profiles_are_isolated_and_objects_are_owned(self):
        await self.save_profile()
        identifier = await self.new_habit()
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (await other.get("/api/calendar/profile")).status_code, 401
            )
            await other.post("/api/calendar/session", json={})
            self.assertEqual(
                (await other.get("/api/calendar/profile")).json()["name"], ""
            )
            self.assertEqual(
                (
                    await other.put(
                        f"/api/calendar/habits/{identifier}", json={"title": "Чужая"}
                    )
                ).status_code,
                404,
            )
            self.assertEqual(
                (
                    await other.put(
                        f"/api/calendar/habits/{identifier}/entries/2026-12-13",
                        json={"completed": True},
                    )
                ).status_code,
                404,
            )
            self.assertEqual(
                (await other.get("/api/calendar/day?date=2026-12-13")).json()["habits"],
                [],
            )

    async def test_origin_check(self):
        for headers in [
            {"Origin": "http://evil.test"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Origin": "null"},
            {"Origin": "http://["},
        ]:
            response = await self.client.post(
                "/api/calendar/habits", json={"title": "Bad"}, headers=headers
            )
            self.assertEqual(response.status_code, 403)
        self.assertEqual(
            (
                await self.client.post(
                    "/api/calendar/habits",
                    json={"title": "Good"},
                    headers={"Origin": "http://test"},
                )
            ).status_code,
            201,
        )

    async def test_profile_validation_and_persistence(self):
        for changes in [
            {"birth_date": "2027-01-01"},
            {"birth_date": "1899-12-31"},
            {"birth_date": "2001-02-29"},
            {"timezone": "No/Zone"},
            {"interests": ["unknown"]},
            {"interests": ["science", "science"]},
            {"name": "   "},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual((await self.save_profile(**changes)).status_code, 422)
        self.assertEqual((await self.save_profile()).status_code, 200)
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            cookies=self.client.cookies,
        ) as restarted:
            profile = (await restarted.get("/api/calendar/profile")).json()
            self.assertEqual(profile["birth_date"], "2000-02-29")
            self.assertEqual(profile["interests"], ["science", "sport"])
            self.assertNotIn("token_hash", profile)
            self.assertNotIn("id", profile)

    async def test_entries_are_date_bound_and_idempotent(self):
        identifier = await self.new_habit()
        path = f"/api/calendar/habits/{identifier}/entries/"
        for value in ["2026-12-12", "2026-12-14"]:
            self.assertEqual(
                (
                    await self.client.put(path + value, json={"completed": True})
                ).status_code,
                422,
            )
        for _ in range(2):
            self.assertEqual(
                (
                    await self.client.put(path + "2026-12-13", json={"completed": True})
                ).status_code,
                200,
            )
        history = (await self.client.get("/api/calendar/history?month=2026-12")).json()
        self.assertEqual(history["days"], [{"date": "2026-12-13", "completed": 1}])
        await self.client.put(path + "2026-12-13", json={"completed": False})
        self.assertEqual(
            (await self.client.get("/api/calendar/history?month=2026-12")).json()[
                "days"
            ],
            [],
        )
        self.assertEqual(
            (
                await self.client.put(path + "2026-12-13", json={"completed": "false"})
            ).status_code,
            422,
        )

    async def test_archive_preserves_history_and_rename_keeps_entries(self):
        identifier = await self.new_habit()
        await self.client.put(
            f"/api/calendar/habits/{identifier}/entries/2026-12-13",
            json={"completed": True},
        )
        await self.client.put(
            f"/api/calendar/habits/{identifier}", json={"title": "Новое название"}
        )
        await self.client.delete(f"/api/calendar/habits/{identifier}")
        day = (await self.client.get("/api/calendar/day?date=2026-12-13")).json()
        self.assertTrue(day["habits"][0]["completed"])
        self.assertFalse(day["habits"][0]["writable"])
        self.assertEqual(day["habits"][0]["title"], "Новое название")
        self.assertEqual(
            (await self.client.get("/api/calendar/day?date=2026-12-14")).json()[
                "habits"
            ],
            [],
        )
        self.assertEqual(
            (
                await self.client.put(
                    f"/api/calendar/habits/{identifier}/entries/2026-12-13",
                    json={"completed": False},
                )
            ).status_code,
            409,
        )
        history = (await self.client.get("/api/calendar/history?month=2026-12")).json()
        self.assertEqual(history["days"][0]["completed"], 1)
        self.assertEqual(history["archived"][0]["id"], identifier)

    async def test_day_read_has_no_random_side_effects(self):
        day = (await self.client.get("/api/calendar/day?date=2026-12-13")).json()
        self.assertIsNone(day["tarot"])
        self.assertIsNone(day["dice"])
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM rituals").fetchone()[0], 0
            )
        self.assertEqual(
            (await self.client.get("/api/calendar/day?date=2111-01-01")).status_code,
            422,
        )
        self.assertEqual(
            (await self.client.get("/api/calendar/history?month=2026-13")).status_code,
            422,
        )

    async def test_tarot_is_saved_per_date_and_dice_can_repeat(self):
        with patch("apps.calendar.backend.router.secrets.randbelow", return_value=20):
            first = (
                await self.client.post("/api/calendar/rituals/2026-12-13/tarot")
            ).json()["tarot"]
        with patch("apps.calendar.backend.router.secrets.randbelow", return_value=0):
            second = (
                await self.client.post("/api/calendar/rituals/2026-12-13/tarot")
            ).json()["tarot"]
            other = (
                await self.client.post("/api/calendar/rituals/2026-12-14/tarot")
            ).json()["tarot"]
        self.assertEqual(first, second)
        self.assertEqual(other["index"], 0)
        with patch("apps.calendar.backend.router.secrets.randbelow", return_value=5):
            for _ in range(2):
                result = (
                    await self.client.post("/api/calendar/rituals/2026-12-13/dice")
                ).json()
        self.assertEqual(result["dice"], 6)
        self.assertEqual(result["rolls"], 2)
        self.assertEqual(
            (await self.client.get("/api/calendar/day?date=2026-12-13")).json()[
                "tarot"
            ],
            first,
        )

    async def test_feedback_replacement_reset_and_persistence(self):
        await self.save_profile()
        identifier = await self.new_habit()
        await self.client.put(
            f"/api/calendar/habits/{identifier}/entries/2026-12-13",
            json={"completed": True},
        )
        feed = (await self.client.get("/api/calendar/news?mode=examples")).json()
        article = next(item for item in feed["articles"] if item["topic"] == "science")
        path = f"/api/calendar/news/{article['id']}/feedback"
        for _ in range(2):
            result = (await self.client.put(path, json={"value": 1})).json()
            self.assertEqual(result["adaptation"]["weights"]["science"], 0.5)
        self.assertEqual(
            (await self.client.get("/api/calendar/adaptation")).json()["weights"][
                "science"
            ],
            0.5,
        )
        result = (await self.client.put(path, json={"value": -1})).json()
        self.assertEqual(result["adaptation"]["weights"]["science"], -0.5)
        await self.client.post("/api/calendar/adaptation/reset")
        result = (await self.client.get("/api/calendar/news?mode=examples")).json()
        self.assertEqual(result["adaptation"]["weights"]["science"], 0)
        self.assertEqual(result["adaptation"]["archived_count"], 1)
        self.assertEqual(
            next(item for item in result["articles"] if item["id"] == article["id"])[
                "feedback"
            ],
            0,
        )
        self.assertTrue(
            (await self.client.get("/api/calendar/day?date=2026-12-13")).json()[
                "habits"
            ][0]["completed"]
        )
        self.assertEqual(
            (await self.client.get("/api/calendar/profile")).json()["interests"],
            ["science", "sport"],
        )
        self.assertEqual(
            (await self.client.put(path, json={"value": 1})).json()["adaptation"][
                "weights"
            ]["science"],
            0.5,
        )
        self.assertEqual(
            (await self.client.put(path, json={"value": 0})).json()["adaptation"][
                "weights"
            ]["science"],
            0,
        )

    async def test_retired_examples_keep_history_without_appearing_in_feed(self):
        await self.client.get("/api/calendar/news?mode=examples")
        with database() as db:
            article = dict(db.execute("SELECT * FROM articles LIMIT 1").fetchone())
            article["id"] = "retired-example"
            article["url"] += "?old=1"
            save_articles(db, [article])
        response = await self.client.put(
            "/api/calendar/news/retired-example/feedback", json={"value": 1}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            "retired-example", [item["id"] for item in response.json()["articles"]]
        )
        self.assertEqual(response.json()["adaptation"]["active_count"], 1)

    async def test_interest_changes_reorder_examples(self):
        await self.save_profile(interests=["sport"])
        self.assertEqual(
            (await self.client.get("/api/calendar/news?mode=examples")).json()[
                "articles"
            ][0]["topic"],
            "sport",
        )
        await self.save_profile(interests=["science"])
        self.assertEqual(
            (await self.client.get("/api/calendar/news?mode=examples")).json()[
                "articles"
            ][0]["topic"],
            "science",
        )

    async def test_sources_cache_partial_failure_and_stale_fallback(self):
        calls = []

        def handler(request):
            calls.append(request.url.host)
            if request.url.host == "tass.ru":
                return httpx.Response(503)
            return httpx.Response(
                200, content=rss(f"https://{request.url.host}/news/test/")
            )

        original = AsyncClient

        def factory(**kwargs):
            return original(**kwargs, transport=httpx.MockTransport(handler))

        with patch(
            "apps.calendar.backend.feeds.httpx.AsyncClient", side_effect=factory
        ):
            await refresh_sources()
            await refresh_sources()
            await refresh_sources(force=True)
        self.assertEqual(len(calls), 3)
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM articles").fetchone()[0], 2
            )
            self.assertIsNotNone(
                db.execute("SELECT error FROM sources WHERE id='tass'").fetchone()[0]
            )
            db.execute("UPDATE sources SET last_attempt=0, success_at=0")

        def failed(**kwargs):
            return original(
                **kwargs,
                transport=httpx.MockTransport(lambda request: httpx.Response(503)),
            )

        with patch("apps.calendar.backend.feeds.httpx.AsyncClient", side_effect=failed):
            feed = (await self.client.get("/api/calendar/news")).json()
        self.assertEqual(len(feed["articles"]), 2)
        self.assertTrue(
            all(source["error"] and source["stale"] for source in feed["sources"])
        )
