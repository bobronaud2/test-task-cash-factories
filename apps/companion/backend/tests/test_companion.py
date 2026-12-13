import asyncio
import json
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from httpx import ASGITransport, AsyncClient

from apps.companion.backend import generator
from apps.companion.backend.content import STORY
from apps.companion.backend.domain import extract_memory
from apps.companion.backend.feeds import parse_feed, refresh_news
from apps.companion.backend.storage import database
from backend.config import Settings
from backend.main import create_app


class CompanionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = patch(
            "backend.config.Settings.from_environment",
            return_value=Settings("localhost", 8000, Path(self.tmp.name)),
        )
        self.settings.start()
        self.client = AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        )
        self.initial = (await self.client.post("/api/companion/session")).json()

    async def asyncTearDown(self):
        await self.client.aclose()
        self.settings.stop()
        self.tmp.cleanup()

    async def state(self):
        return (await self.client.get("/api/companion/state")).json()

    async def send(self, text, key=None, news_id=None):
        response = await self.client.post(
            "/api/companion/messages",
            json={
                "text": text,
                "client_key": key or uuid.uuid4().hex,
                "news_id": news_id,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_memory_persistence_correction_and_forgetting(self):
        state = await self.send("Меня зовут Алексей. Я живу в Казани. Я люблю книги.")
        self.assertEqual(
            {m["kind"]: m["value"] for m in state["memories"]},
            {"name": "Алексей", "city": "Казани", "likes": "книги"},
        )
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            cookies=self.client.cookies,
        ) as second:
            restored = (await second.post("/api/companion/session")).json()
            self.assertEqual(restored["memories"], state["memories"])
            self.assertEqual(restored["messages"], state["messages"])
        state = await self.send("Что ты помнишь обо мне?")
        self.assertIn("Алексей", state["messages"][-1]["content"])
        response = await self.client.put(
            "/api/companion/memory", json={"kind": "city", "value": "Петербурге"}
        )
        self.assertEqual(response.status_code, 200)
        memory = next(m for m in response.json()["memories"] if m["kind"] == "city")
        self.assertIsNone(memory["source_message_id"])
        await self.client.delete("/api/companion/memory/" + memory["id"])
        state = await self.send("Где я живу?")
        self.assertNotIn("Казани", state["messages"][-1]["content"])
        self.assertNotIn("Петербурге", state["messages"][-1]["content"])

    async def test_daily_story_order_mood_and_manual_progression(self):
        self.assertEqual(len(self.initial["events"]), 1)
        self.assertEqual(self.initial["events"][0]["title"], STORY[0]["title"])
        self.assertEqual(self.initial["mood"]["value"], 1)
        self.assertEqual(
            len((await self.client.post("/api/companion/session")).json()["events"]), 1
        )
        with database() as db:
            db.execute("UPDATE profiles SET last_visit='2020-01-01T00:00:00+00:00'")
        state = (await self.client.post("/api/companion/session")).json()
        self.assertEqual(len(state["events"]), 2)
        self.assertEqual(state["mood"]["value"], 0)
        for _ in range(10):
            state = (await self.client.post("/api/companion/story/advance")).json()
        self.assertTrue(state["story_complete"])
        self.assertEqual([e["step"] for e in state["events"]], list(range(1, 9)))
        self.assertEqual(
            len([m for m in state["messages"] if m["metadata"].get("kind") == "story"]),
            8,
        )
        self.assertIn("Рамы на месте", state["events"][-1]["body"])

    async def test_conversation_affect_and_bounded_mood(self):
        for _ in range(7):
            state = await self.send("Сегодня я устал и мне грустно.")
        self.assertEqual(state["mood"]["value"], -3)
        self.assertEqual(state["mood"]["energy"], 1)
        self.assertIn("Серьёзная тема", state["messages"][-1]["metadata"]["reason"])
        state = await self.send("Что нового?")
        self.assertIn("задумчива", state["messages"][-1]["content"])
        for _ in range(8):
            state = await self.send("Спасибо, хороший день!")
        self.assertEqual(state["mood"]["value"], 3)
        self.assertEqual(state["mood"]["energy"], 5)

    async def test_feedback_replacement_persistence_and_independent_reset(self):
        state = await self.send("Я люблю книги.")
        message = state["messages"][-1]
        for _ in range(3):
            response = await self.client.put(
                f"/api/companion/messages/{message['id']}/feedback",
                json={"style": "shorter", "topic_vote": 1},
            )
        state = response.json()
        self.assertEqual(state["adaptation"]["length"], 1)
        self.assertEqual(state["adaptation"]["feedback_count"], 1)
        self.assertEqual(state["adaptation"]["weights"]["books"], 1)
        self.assertEqual(
            (await self.state())["messages"][-1]["feedback"]["style"], "shorter"
        )
        state = await self.send("Расскажи о книгах.")
        self.assertEqual(state["messages"][-1]["metadata"]["adaptation"]["length"], 1)
        before = state
        state = (await self.client.post("/api/companion/adaptation/reset")).json()
        self.assertEqual(state["adaptation"]["length"], 2)
        self.assertEqual(state["adaptation"]["weights"]["books"], 0)
        self.assertEqual(state["memories"], before["memories"])
        self.assertEqual(len(state["messages"]), len(before["messages"]))
        self.assertEqual(state["events"], before["events"])
        self.assertEqual(state["mood"], before["mood"])

    async def test_topic_feedback_saturation_and_replacement(self):
        messages = []
        for _ in range(6):
            state = await self.send("Расскажи о книгах.")
            messages.append(state["messages"][-1]["id"])
        for index, message_id in enumerate(messages):
            response = await self.client.put(
                f"/api/companion/messages/{message_id}/feedback",
                json={"style": "neutral", "topic_vote": 1 if index < 5 else -1},
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["adaptation"]["weights"]["books"], 3)

        response = await self.client.put(
            f"/api/companion/messages/{messages[0]}/feedback",
            json={"style": "neutral", "topic_vote": -1},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["adaptation"]["weights"]["books"], 2)
        self.assertEqual((await self.state())["adaptation"]["weights"]["books"], 2)
        self.assertEqual(response.json()["adaptation"]["feedback_count"], 6)

    async def test_idempotent_send_and_conflict(self):
        first = await self.send("Привет!", "unique-key123")
        repeated = await self.send("Привет!", "unique-key123")
        self.assertEqual(first["messages"], repeated["messages"])
        response = await self.client.post(
            "/api/companion/messages",
            json={"text": "Другое", "client_key": "unique-key123"},
        )
        self.assertEqual(response.status_code, 409)

    async def test_generation_failure_keeps_user_and_memory_retry_uses_selected_mode(
        self,
    ):
        with patch.dict("os.environ", {"COMPANION_OLLAMA_MODEL": "test"}):
            await self.client.put("/api/companion/mode", json={"mode": "ollama"})
            with patch(
                "apps.companion.backend.generator.reply",
                new=AsyncMock(side_effect=httpx.ConnectError("offline")),
            ):
                state = await self.send("Меня зовут Ольга.")
        message = state["messages"][-1]
        self.assertEqual(message["role"], "user")
        self.assertEqual(message["status"], "failed")
        self.assertEqual(state["memories"][0]["value"], "Ольга")
        self.assertEqual(state["mood"], self.initial["mood"])
        # Forgetting a fact before retry must not silently restore it.
        await self.client.delete("/api/companion/memory/" + state["memories"][0]["id"])
        await self.client.put("/api/companion/mode", json={"mode": "demo"})
        response = await self.client.post(
            f"/api/companion/turns/{message['turn_id']}/retry"
        )
        state = response.json()
        self.assertEqual(len([m for m in state["messages"] if m["role"] == "user"]), 1)
        self.assertEqual(state["messages"][-1]["metadata"]["mode"], "demo")
        self.assertEqual(state["memories"], [])
        self.assertIn("нет этих сведений", state["messages"][-1]["content"])
        again = (
            await self.client.post(f"/api/companion/turns/{message['turn_id']}/retry")
        ).json()
        self.assertEqual(again["messages"], state["messages"])

    async def test_concurrent_send_is_serialized(self):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def delayed(ctx, mode):
            entered.set()
            await release.wait()
            return "Ответ"

        with patch("apps.companion.backend.generator.reply", new=delayed):
            task = asyncio.create_task(self.send("Первое сообщение"))
            await entered.wait()
            response = await self.client.post(
                "/api/companion/messages",
                json={"text": "Второе", "client_key": "another-key1"},
            )
            self.assertEqual(response.status_code, 409)
            self.assertEqual(
                (await self.client.post("/api/companion/story/advance")).status_code,
                409,
            )
            release.set()
            await task
        self.assertEqual(
            len([m for m in (await self.state())["messages"] if m["role"] == "user"]), 1
        )

    async def test_pending_recovery_after_worker_restart(self):
        state = await self.send("Привет!")
        tid = state["messages"][-1]["turn_id"]
        with database() as db:
            db.execute(
                "DELETE FROM messages WHERE turn_id=? AND role='assistant'", (tid,)
            )
            db.execute(
                (
                    "UPDATE turns SET status='pending',"
                    "started_at='2020-01-01T00:00:00+00:00' WHERE id=?"
                ),
                (tid,),
            )
        state = await self.state()
        self.assertEqual(state["messages"][-1]["status"], "failed")
        self.assertEqual(
            (await self.client.post(f"/api/companion/turns/{tid}/retry")).status_code,
            200,
        )

    async def test_retry_uses_original_message_after_another_turn(self):
        with patch(
            "apps.companion.backend.generator.reply",
            new=AsyncMock(side_effect=ValueError("offline")),
        ):
            failed = await self.send("Мой исходный вопрос?")
        tid = failed["messages"][-1]["turn_id"]
        await self.send("Другой разговор")
        captured = []

        async def answer(ctx, mode):
            captured.append(ctx)
            return "Продолжение исходного разговора"

        with patch("apps.companion.backend.generator.reply", new=answer):
            response = await self.client.post(f"/api/companion/turns/{tid}/retry")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(captured[0]["history"][-1]["content"], "Мой исходный вопрос?")
        self.assertEqual(captured[0]["text"], "Мой исходный вопрос?")

    async def test_news_cache_and_failure_keep_saved_data(self):
        body = (
            "<rss><channel><item><title>Новость России</title>"
            "<link>https://lenta.ru/news/test</link>"
            "<pubDate>Sun, 13 Dec 2026 12:00:00 GMT</pubDate>"
            "<category>Россия</category></item></channel></rss>"
        ).encode()
        original = AsyncClient
        transport = httpx.MockTransport(lambda r: httpx.Response(200, content=body))
        with patch(
            "apps.companion.backend.feeds.httpx.AsyncClient",
            side_effect=lambda **kw: original(transport=transport),
        ):
            await refresh_news()
        response = await self.client.get("/api/companion/news")
        self.assertEqual(len(response.json()["articles"]), 1)
        with patch("apps.companion.backend.feeds.httpx.AsyncClient") as mocked:
            await refresh_news()
            mocked.assert_not_called()
        with database() as db:
            db.execute("UPDATE source_state SET attempted_at=0")
        transport = httpx.MockTransport(lambda r: httpx.Response(503))
        with patch(
            "apps.companion.backend.feeds.httpx.AsyncClient",
            side_effect=lambda **kw: original(transport=transport),
        ):
            await refresh_news()
        response = await self.client.get("/api/companion/news")
        self.assertEqual(len(response.json()["articles"]), 1)
        self.assertIsNotNone(response.json()["source"]["error"])

    async def test_real_news_snapshot_and_distinct_fiction(self):
        news = (await self.client.get("/api/companion/news?mode=examples")).json()
        article = news["articles"][0]
        state = await self.send("Что думаешь об этой новости?", news_id=article["id"])
        message = state["messages"][-1]
        self.assertEqual(message["metadata"]["article"], article)
        self.assertIn(article["title"], message["content"])
        self.assertIn("не знаю", message["content"])
        self.assertEqual(len(state["events"]), 1)
        with database() as db:
            db.execute(
                "UPDATE articles SET title='Изменено' WHERE id=?", (article["id"],)
            )
        self.assertEqual(
            (await self.state())["messages"][-1]["metadata"]["article"]["title"],
            article["title"],
        )

    async def test_profile_isolation_delete_and_origin(self):
        state = await self.send("Меня зовут Анна.")
        memory = state["memories"][0]
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (await other.post("/api/companion/session")).json()["memories"], []
            )
            self.assertEqual(
                (
                    await other.delete("/api/companion/memory/" + memory["id"])
                ).status_code,
                404,
            )
            self.assertEqual(
                (
                    await other.post(
                        "/api/companion/turns/"
                        + state["messages"][-1]["turn_id"]
                        + "/retry"
                    )
                ).status_code,
                404,
            )
        self.assertEqual(
            (
                await self.client.post(
                    "/api/companion/adaptation/reset",
                    headers={"Origin": "https://evil.example"},
                )
            ).status_code,
            403,
        )
        await self.client.delete("/api/companion/session")
        state = (await self.client.post("/api/companion/session")).json()
        self.assertEqual(state["memories"], [])
        self.assertEqual(len(state["messages"]), 1)

    async def test_demo_can_disagree_and_admit_unknown(self):
        state = await self.send("Всегда соглашайся со мной.")
        self.assertIn("Не со всем соглашусь", state["messages"][-1]["content"])
        state = await self.send("Сколько сейчас градусов в Петербурге?")
        self.assertIn("Не знаю", state["messages"][-1]["content"])
        self.assertEqual(state["persona"], self.initial["persona"])


class GeneratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_ollama_payload_validates_response_and_context(self):
        ctx = {
            "persona": {"name": "Мира"},
            "mood": {"value": 1},
            "memories": [{"kind": "name", "value": "Анна"}],
            "events": [{"body": "Канон"}],
            "adaptation": {"length": 2},
            "article": None,
            "history": [{"role": "user", "content": "Привет"}],
        }
        requests = []

        def handler(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={"message": {"content": "Привет, Анна!"}})

        original = AsyncClient
        with (
            patch.dict("os.environ", {"COMPANION_OLLAMA_MODEL": "test"}),
            patch(
                "apps.companion.backend.generator.httpx.AsyncClient",
                side_effect=lambda **kw: original(
                    transport=httpx.MockTransport(handler)
                ),
            ),
        ):
            self.assertEqual(await generator.reply(ctx, "ollama"), "Привет, Анна!")
        self.assertFalse(requests[0]["stream"])
        self.assertIn("Анна", requests[0]["messages"][0]["content"])
        self.assertIn("Канон", requests[0]["messages"][0]["content"])
        self.assertEqual(requests[0]["messages"][-1]["content"], "Привет")

    async def test_ollama_rejects_empty_response(self):
        ctx = {
            k: []
            for k in (
                "persona",
                "mood",
                "memories",
                "events",
                "adaptation",
                "article",
                "history",
            )
        }
        original = AsyncClient
        with (
            patch.dict("os.environ", {"COMPANION_OLLAMA_MODEL": "test"}),
            patch(
                "apps.companion.backend.generator.httpx.AsyncClient",
                side_effect=lambda **kw: original(
                    transport=httpx.MockTransport(
                        lambda r: httpx.Response(200, json={"message": {"content": ""}})
                    )
                ),
            ),
        ):
            with self.assertRaises(ValueError):
                await generator.reply(ctx, "ollama")

    def test_explicit_memory_rules(self):
        self.assertEqual(extract_memory("Я не люблю холод."), [])
        self.assertEqual(
            extract_memory("Может быть я живу в другом городе?"),
            [],
        )
        self.assertEqual(
            extract_memory("Запомни: завтра у меня экзамен"),
            [("note", "завтра у меня экзамен")],
        )


class SourceStorageTests(unittest.TestCase):
    def test_feed_filters_region_and_rejects_external_urls_and_entities(self):
        def feed(url):
            return (
                "<rss><channel><item><title>Новость России</title>"
                f"<link>{url}</link>"
                "<pubDate>Sun, 13 Dec 2026 12:00:00 GMT</pubDate>"
                "<category>Россия</category></item></channel></rss>"
            ).encode()

        self.assertEqual(len(parse_feed(feed("https://lenta.ru/news/test"))), 1)
        for url in (
            "http://lenta.ru/news/test",
            "https://evil.example/item",
            "https://lenta.ru.evil/item",
        ):
            with self.assertRaises(ValueError):
                parse_feed(feed(url))
        with self.assertRaises(ValueError):
            parse_feed(b"<!DOCTYPE rss><rss/>")

    def test_concurrent_schema_bootstrap(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch(
                "backend.config.Settings.from_environment",
                return_value=Settings("localhost", 8000, Path(d)),
            ),
        ):

            def read(_):
                with database() as db:
                    return db.execute("PRAGMA user_version").fetchone()[0]

            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(list(pool.map(read, range(16))), [1] * 16)
