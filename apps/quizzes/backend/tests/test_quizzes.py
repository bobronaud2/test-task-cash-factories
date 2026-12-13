import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from httpx import ASGITransport, AsyncClient

from apps.quizzes.backend.domain import generate
from apps.quizzes.backend.sources import (
    ANALYTICS,
    claim_ids,
    examples,
    fetch,
    media,
    refresh_topics,
    safe_url,
)
from apps.quizzes.backend.storage import database
from backend.config import Settings
from backend.main import create_app


class QuizTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = patch(
            "backend.config.Settings.from_environment",
            return_value=Settings("127.0.0.1", 8000, Path(self.tmp.name)),
        )
        self.settings.start()
        self.client = AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        )
        await self.client.get("/api/quizzes/workspace")
        data = (await self.client.get("/api/quizzes/topics?mode=examples")).json()
        self.topic_id = data["topics"][0]["id"]

    async def asyncTearDown(self):
        await self.client.aclose()
        self.settings.stop()
        self.tmp.cleanup()

    async def workspace(self):
        return (await self.client.get("/api/quizzes/workspace")).json()

    async def batch(self):
        response = await self.client.post(
            "/api/quizzes/batches", json={"topic_id": self.topic_id}
        )
        self.assertEqual(response.status_code, 201, response.text)
        state = await self.workspace()
        return next(b for b in state["batches"] if b["id"] == response.json()["id"])

    async def ready(self, quiz):
        response = await self.client.put(
            f"/api/quizzes/quizzes/{quiz['id']}/status",
            json={"revision": quiz["revision"], "status": "ready"},
        )
        self.assertEqual(response.status_code, 200, response.text)

    async def start(self, quiz):
        response = await self.client.post(f"/api/quizzes/quizzes/{quiz['id']}/attempts")
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    async def complete(self, quiz, correct=True):
        attempt = await self.start(quiz)
        for q in quiz["questions"]:
            index = q["options"].index(q["answer"])
            if not correct:
                index = (index + 1) % len(q["options"])
            response = await self.client.put(
                f"/api/quizzes/attempts/{attempt['id']}/answer",
                json={"question_id": q["id"], "option": index},
            )
            self.assertEqual(response.status_code, 200)
        response = await self.client.post(
            f"/api/quizzes/attempts/{attempt['id']}/finish"
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_five_distinct_quizzes_with_provenance(self):
        batch = await self.batch()
        signatures = set()
        for quiz in batch["quizzes"]:
            self.assertEqual(len(quiz["questions"]), 5)
            self.assertEqual(quiz["status"], "draft")
            signatures.add(frozenset(q["id"] for q in quiz["questions"]))
            self.assertEqual({q["kind"] for q in quiz["questions"]}, {"text", "image"})
            for q in quiz["questions"]:
                self.assertIn(q["answer"], q["options"])
                self.assertEqual(len(q["options"]), 4)
                self.assertTrue(q["sources"][0]["url"].startswith("https://"))
                self.assertTrue(q["fact_id"])
                if q["media"]:
                    self.assertTrue(q["media"]["license"])
                    self.assertTrue(q["media"]["author"])
        self.assertEqual(len(signatures), 5)

    async def test_attempt_snapshot_edit_and_persistence(self):
        quiz = (await self.batch())["quizzes"][0]
        await self.ready(quiz)
        attempt = await self.start(quiz)
        self.assertNotIn("answer", attempt["questions"][0])
        self.assertNotIn("sources", attempt["questions"][0])
        self.assertEqual((await self.start(quiz))["id"], attempt["id"])
        first = quiz["questions"][0]
        selected = first["options"].index(first["answer"])
        await self.client.put(
            f"/api/quizzes/attempts/{attempt['id']}/answer",
            json={"question_id": first["id"], "option": selected},
        )
        # A separate app instance and client retain the same browser session.
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            cookies=self.client.cookies,
        ) as second:
            restored = (
                await second.get(f"/api/quizzes/attempts/{attempt['id']}")
            ).json()
            self.assertEqual(restored["answers"][first["id"]], selected)
        edited = copy.deepcopy(quiz)
        edited["questions"][0]["answer"] = first["options"][(selected + 1) % 4]
        response = await self.client.put(
            f"/api/quizzes/quizzes/{quiz['id']}", json=edited
        )
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(saved["status"], "draft")
        for q in quiz["questions"][1:]:
            await self.client.put(
                f"/api/quizzes/attempts/{attempt['id']}/answer",
                json={
                    "question_id": q["id"],
                    "option": q["options"].index(q["answer"]),
                },
            )
        result = (
            await self.client.post(f"/api/quizzes/attempts/{attempt['id']}/finish")
        ).json()
        self.assertEqual(result["score"], 5)
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["questions"][0]["answer"], first["answer"])
        await self.ready(saved)
        newer = await self.start(saved)
        self.assertEqual(newer["revision"], 2)
        self.assertNotEqual(newer["id"], attempt["id"])

    async def test_status_validation_and_revision_conflicts(self):
        quiz = (await self.batch())["quizzes"][0]
        self.assertEqual(
            (
                await self.client.post(f"/api/quizzes/quizzes/{quiz['id']}/attempts")
            ).status_code,
            409,
        )
        bad = copy.deepcopy(quiz)
        bad["questions"][0]["options"] = ["Одинаково"] * 4
        self.assertEqual(
            (
                await self.client.put(f"/api/quizzes/quizzes/{quiz['id']}", json=bad)
            ).status_code,
            422,
        )
        bad = copy.deepcopy(quiz)
        bad["questions"][0]["answer"] = "нет такого варианта"
        self.assertEqual(
            (
                await self.client.put(f"/api/quizzes/quizzes/{quiz['id']}", json=bad)
            ).status_code,
            422,
        )
        self.assertEqual(
            (
                await self.client.put(f"/api/quizzes/quizzes/{quiz['id']}", json=quiz)
            ).status_code,
            200,
        )
        self.assertEqual(
            (
                await self.client.put(f"/api/quizzes/quizzes/{quiz['id']}", json=quiz)
            ).status_code,
            409,
        )
        response = await self.client.put(
            f"/api/quizzes/quizzes/{quiz['id']}/status",
            json={"revision": 1, "status": "ready"},
        )
        self.assertEqual(response.status_code, 409)

    async def test_scoring_idempotence_and_validation(self):
        quiz = (await self.batch())["quizzes"][0]
        await self.ready(quiz)
        attempt = await self.start(quiz)
        self.assertEqual(
            (
                await self.client.post(f"/api/quizzes/attempts/{attempt['id']}/finish")
            ).status_code,
            422,
        )
        self.assertEqual(
            (
                await self.client.put(
                    f"/api/quizzes/attempts/{attempt['id']}/answer",
                    json={"question_id": quiz["questions"][0]["id"], "option": True},
                )
            ).status_code,
            422,
        )
        result = await self.complete(quiz, correct=False)
        self.assertEqual(result["score"], 0)
        again = (
            await self.client.post(f"/api/quizzes/attempts/{result['id']}/finish")
        ).json()
        self.assertEqual(again, result)
        self.assertEqual((await self.workspace())["adaptation"]["attempt_count"], 1)
        response = await self.client.put(
            f"/api/quizzes/attempts/{result['id']}/answer",
            json={"question_id": quiz["questions"][0]["id"], "option": 0},
        )
        self.assertEqual(response.status_code, 409)

    async def test_adaptation_reset_and_difficulty(self):
        quiz = (await self.batch())["quizzes"][0]
        await self.ready(quiz)
        for _ in range(3):
            await self.complete(quiz, correct=False)
        state = (await self.workspace())["adaptation"]
        self.assertEqual(state["option_count"], 3)
        batch = await self.batch()
        self.assertEqual(batch["option_count"], 3)
        self.assertTrue(
            all(len(q["options"]) == 3 for q in batch["quizzes"][0]["questions"])
        )
        await self.client.post("/api/quizzes/adaptation/reset")
        state = await self.workspace()
        self.assertEqual(state["adaptation"]["option_count"], 4)
        self.assertEqual(state["adaptation"]["attempt_count"], 0)
        self.assertEqual(len(state["attempts"]), 3)
        self.assertEqual(len(state["batches"]), 2)
        for _ in range(3):
            await self.complete(quiz, correct=True)
        self.assertEqual((await self.workspace())["adaptation"]["option_count"], 5)
        self.assertEqual((await self.batch())["option_count"], 5)

    async def test_profile_isolation_and_delete(self):
        quiz = (await self.batch())["quizzes"][0]
        await self.ready(quiz)
        attempt = await self.start(quiz)
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (await other.get("/api/quizzes/workspace")).json()["batches"], []
            )
            for path in (f"/quizzes/{quiz['id']}", f"/attempts/{attempt['id']}"):
                self.assertEqual(
                    (await other.get("/api/quizzes" + path)).status_code, 404
                )
            await other.delete("/api/quizzes/workspace")
        self.assertEqual(len((await self.workspace())["batches"]), 1)
        await self.client.delete("/api/quizzes/workspace")
        self.assertEqual((await self.workspace())["batches"], [])
        with database() as db:
            for table in ("batches", "quizzes", "revisions", "attempts"):
                self.assertEqual(
                    db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0
                )

    async def test_batch_keeps_popularity_snapshot_and_order(self):
        batch = await self.batch()
        original_topic = batch["topic"]
        self.assertEqual(
            [q["title"].rsplit(" ", 1)[-1] for q in batch["quizzes"]],
            ["1", "2", "3", "4", "5"],
        )
        with database() as db:
            updated_topic = {**original_topic, "views": 1, "period": "2030-01-01"}
            db.execute(
                "UPDATE topics SET payload=? WHERE id=?",
                (json.dumps(updated_topic), self.topic_id),
            )
        saved = (await self.workspace())["batches"][0]
        self.assertEqual(saved["topic"], original_topic)
        quiz = saved["quizzes"][0]
        self.assertEqual(quiz["source_context"]["topic"], original_topic)
        self.assertTrue(quiz["source_context"]["fetched_at"])

    async def test_examples_have_local_media(self):
        material = examples()["materials"][self.topic_id]
        for q in material["candidates"]:
            if not q["media"]:
                continue
            url = q["media"]["url"]
            self.assertTrue(url.startswith("/api/quizzes/example-media/"))
            response = await self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers["content-type"].startswith("image/"))
            self.assertGreater(len(response.content), 1000)
        missing = await self.client.get("/api/quizzes/example-media/missing.jpg")
        self.assertEqual(missing.status_code, 404)

    async def test_inflight_attempt_stays_in_old_adaptation_period(self):
        quiz = (await self.batch())["quizzes"][0]
        await self.ready(quiz)
        await self.start(quiz)
        await self.client.post("/api/quizzes/adaptation/reset")
        await self.complete(quiz)
        state = await self.workspace()
        self.assertEqual(state["adaptation"]["attempt_count"], 0)
        self.assertEqual(len(state["attempts"]), 1)

    async def test_source_errors_cached_materials_and_generation_error(self):
        with patch(
            "apps.quizzes.backend.sources.prepare",
            new=AsyncMock(side_effect=httpx.ConnectError("offline")),
        ):
            with database() as db:
                topic = {
                    "id": "live-test",
                    "title": "Тема",
                    "url": "https://ru.wikipedia.org",
                }
                db.execute(
                    "INSERT INTO topics(id,mode,payload) VALUES(?,?,?)",
                    ("live-test", "live", json.dumps(topic)),
                )
            response = await self.client.post(
                "/api/quizzes/materials/prepare", json={"topic_id": "live-test"}
            )
            self.assertEqual(response.status_code, 502)
            self.assertEqual(response.json()["detail"]["stage"], "materials")
            throttled = await self.client.post(
                "/api/quizzes/materials/prepare", json={"topic_id": "live-test"}
            )
            self.assertEqual(throttled.status_code, 429)
            with database() as db:
                db.execute("UPDATE topics SET attempted_at=0 WHERE id='live-test'")
            with patch(
                "apps.quizzes.backend.sources.prepare",
                new=AsyncMock(side_effect=TimeoutError),
            ):
                timeout = await self.client.post(
                    "/api/quizzes/materials/prepare", json={"topic_id": "live-test"}
                )
                self.assertEqual(timeout.status_code, 504)
            self.assertEqual(
                (
                    await self.client.get(
                        "/api/quizzes/materials?topic_id=" + self.topic_id
                    )
                ).status_code,
                200,
            )
        with database() as db:
            db.execute(
                "UPDATE topics SET materials=? WHERE id=?",
                (json.dumps({"title": "Тема", "candidates": []}), self.topic_id),
            )
        response = await self.client.post(
            "/api/quizzes/batches", json={"topic_id": self.topic_id}
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["stage"], "generation")
        self.assertEqual((await self.workspace())["batches"], [])

    async def test_request_origin_policy(self):
        response = await self.client.post(
            "/api/quizzes/adaptation/reset", headers={"Origin": "https://evil.example"}
        )
        self.assertEqual(response.status_code, 403)
        response = await self.client.get("/api/quizzes/workspace")
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_refresh_latest_day_fallback_cache_and_failure(self):
        def handler(request):
            if request.url.path.endswith("/12"):
                return httpx.Response(404)
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "articles": [
                                {
                                    "article": "Заглавная_страница",
                                    "rank": 1,
                                    "views": 100,
                                },
                                {"article": "Тестовая_тема", "rank": 2, "views": 80},
                            ]
                        }
                    ]
                },
            )

        transport = httpx.MockTransport(handler)
        with patch(
            "apps.quizzes.backend.sources.client",
            side_effect=lambda: AsyncClient(transport=transport),
        ):
            await refresh_topics()
        data = (await self.client.get("/api/quizzes/topics")).json()
        self.assertEqual(data["topics"][0]["title"], "Тестовая тема")
        self.assertEqual(data["topics"][0]["views"], 80)
        with patch("apps.quizzes.backend.sources.client") as mocked:
            await refresh_topics()
            mocked.assert_not_called()
        with database() as db:
            db.execute("UPDATE source_state SET attempted_at=0")
        with patch(
            "apps.quizzes.backend.sources.fetch",
            new=AsyncMock(side_effect=ValueError("bad")),
        ):
            await refresh_topics()
        data = (await self.client.get("/api/quizzes/topics")).json()
        self.assertIsNotNone(data["source"]["error"])
        self.assertEqual(len(data["topics"]), 1)


class BootstrapTests(unittest.TestCase):
    def test_concurrent_first_requests_create_database_once(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings("127.0.0.1", 8000, Path(directory))
            with patch(
                "backend.config.Settings.from_environment", return_value=settings
            ):

                def read_schema(_):
                    with database() as db:
                        return db.execute("PRAGMA user_version").fetchone()[0]

                with ThreadPoolExecutor(max_workers=8) as pool:
                    self.assertEqual(list(pool.map(read_schema, range(16))), [1] * 16)


class SourceTests(unittest.IsolatedAsyncioTestCase):
    async def test_response_limit_and_media_license(self):
        async with AsyncClient(
            transport=httpx.MockTransport(
                lambda r: httpx.Response(200, content=b"x" * 5_000_001)
            )
        ) as http:
            with self.assertRaises(ValueError):
                await fetch(http, ANALYTICS)
        image = {
            "query": {
                "pages": {
                    "1": {
                        "imageinfo": [
                            {
                                "thumburl": "https://upload.wikimedia.org/image.jpg",
                                "extmetadata": {
                                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                    "Artist": {"value": "<b>Автор</b>"},
                                    "LicenseUrl": {
                                        "value": "https://creativecommons.org/licenses/by-sa/4.0/"
                                    },
                                },
                            }
                        ]
                    }
                }
            }
        }
        async with AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=image))
        ) as http:
            result = await media(http, "image.jpg")
            self.assertEqual(result["author"], "Автор")
            del image["query"]["pages"]["1"]["imageinfo"][0]["extmetadata"]["Artist"]
            self.assertIsNone(await media(http, "image.jpg"))

    def test_examples_all_generate_without_network(self):
        for material in examples()["materials"].values():
            for count in (3, 4, 5):
                sets = generate(material, count, "test")
                self.assertEqual(len(sets), 5)
                self.assertTrue(
                    all(
                        len(q["options"]) == count for s in sets for q in s["questions"]
                    )
                )

    def test_source_urls_and_qualified_claims(self):
        self.assertFalse(
            safe_url(
                "https://upload.wikimedia.org.evil/image", ("upload.wikimedia.org",)
            )
        )
        self.assertFalse(
            safe_url("http://upload.wikimedia.org/image", ("upload.wikimedia.org",))
        )
        self.assertEqual(
            claim_ids(
                {
                    "claims": {
                        "P17": [
                            {
                                "qualifiers": {"P580": []},
                                "mainsnak": {
                                    "datatype": "wikibase-item",
                                    "datavalue": {"value": {"id": "Q1"}},
                                },
                            }
                        ]
                    }
                },
                "P17",
            ),
            [],
        )
