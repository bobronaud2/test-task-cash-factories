import json
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from apps.animals.backend.domain import interpret, knowledge
from apps.animals.backend.storage import database
from backend.config import Settings
from backend.main import create_app


class AnimalTests(unittest.IsolatedAsyncioTestCase):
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
        await self.client.get("/api/animals/workspace")

    async def asyncTearDown(self):
        await self.client.aclose()
        self.settings.stop()
        self.tmp.cleanup()

    async def workspace(self):
        return (await self.client.get("/api/animals/workspace")).json()

    async def observe(
        self, species="dog", signals=None, contexts=None, note="", key=None
    ):
        payload = {
            "client_key": key or uuid.uuid4().hex,
            "species": species,
            "signals": signals if signals is not None else ["dog_wag"],
            "contexts": contexts or [],
            "note": note,
        }
        response = await self.client.post("/api/animals/observations", json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    async def vote(
        self,
        observation,
        rule="dog_play",
        value=1,
        reason="После сигнала собака предложила игру и подошла с игрушкой.",
    ):
        response = await self.client.put(
            f"/api/animals/observations/{observation['id']}/feedback",
            json={"rule_id": rule, "value": value, "reason": reason},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_examples_are_species_specific_and_sourced(self):
        for species in knowledge()["species"]:
            sample = species["examples"][0]
            observation = await self.observe(
                species["id"], sample["signals"], sample["contexts"], sample["note"]
            )
            result = observation["result"]
            self.assertEqual(result["status"], "interpreted")
            self.assertEqual(result["species"], species["id"])
            for candidate in result["candidates"]:
                self.assertEqual(candidate["species"], species["id"])
                self.assertTrue(candidate["sources"])
                self.assertTrue(
                    all(
                        source["url"].startswith("https://")
                        for source in candidate["sources"]
                    )
                )
                self.assertLessEqual(candidate["score"], 85)
                self.assertGreaterEqual(candidate["score"], 0)

    async def test_note_and_context_alone_are_not_evidence(self):
        observation = await self.observe(
            "cat", [], ["quiet"], "Кошка мурлычет и медленно моргает"
        )
        self.assertEqual(observation["result"]["status"], "insufficient")
        self.assertEqual(
            observation["result"]["input"]["note"], "Кошка мурлычет и медленно моргает"
        )
        self.assertTrue(
            all(c["score"] == 0 for c in observation["result"]["candidates"])
        )
        self.assertTrue(
            all(c["bonus"] == 0 for c in observation["result"]["candidates"])
        )
        self.assertEqual((await self.workspace())["observations"][0]["score"], None)

    async def test_ambiguous_purring_has_alternatives_and_limited_confidence(self):
        observation = await self.observe("cat", ["cat_purr"])
        result = observation["result"]
        self.assertEqual(result["status"], "limited")
        self.assertEqual(len([c for c in result["candidates"] if c["supported"]]), 3)
        self.assertTrue(all(c["score"] <= 45 for c in result["candidates"]))
        self.assertIn("не вероятность", result["confidence_note"])

    async def test_contradictory_posture_does_not_produce_definite_answer(self):
        observation = await self.observe(
            "rabbit", ["rabbit_relaxed", "rabbit_tense", "rabbit_binky"], ["quiet"]
        )
        result = observation["result"]
        self.assertEqual(result["status"], "insufficient")
        self.assertTrue(result["contradictions"])
        self.assertTrue(all(c["score"] <= 35 for c in result["candidates"]))
        response = await self.client.put(
            f"/api/animals/observations/{observation['id']}/feedback",
            json={
                "rule_id": "rabbit_comfort",
                "value": 1,
                "reason": "Наблюдал спокойную позу после прыжков.",
            },
        )
        self.assertEqual(response.status_code, 422)

    async def test_negative_evidence_is_visible_and_limits_interpretation(self):
        observation = await self.observe(
            "cat",
            ["cat_tail_up", "cat_slow_blink", "cat_relaxed", "cat_hiss"],
            ["quiet"],
        )
        result = observation["result"]
        self.assertEqual(result["status"], "limited")
        self.assertTrue(result["candidates"][0]["against_matches"])
        self.assertIn(
            "Шипит", [s["label"] for s in result["candidates"][0]["against_matches"]]
        )

    async def test_invalid_species_and_cross_species_signals_are_rejected(self):
        cases = [
            {"species": "bird", "signals": []},
            {"species": "cat", "signals": ["dog_wag"]},
            {"species": "rabbit", "signals": ["rabbit_thump", "rabbit_thump"]},
            {"species": "dog", "signals": [], "contexts": ["unknown"]},
        ]
        for data in cases:
            response = await self.client.post(
                "/api/animals/observations",
                json={"client_key": uuid.uuid4().hex, **data},
            )
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual((await self.workspace())["observations"], [])

    async def test_feedback_reorders_next_result_without_changing_confidence(self):
        original = await self.observe()
        self.assertEqual(original["result"]["candidates"][0]["id"], "dog_arousal")
        reviewed = await self.vote(original)
        self.assertEqual(reviewed["observation"]["result"], original["result"])
        newer = await self.observe()
        self.assertEqual(newer["result"]["candidates"][0]["id"], "dog_play")
        before = {c["id"]: c["score"] for c in original["result"]["candidates"]}
        after = {c["id"]: c["score"] for c in newer["result"]["candidates"]}
        self.assertEqual(before, after)
        self.assertEqual(newer["result"]["candidates"][0]["bonus"], 2)
        self.assertEqual(
            newer["result"]["candidates"][0]["adaptation_evidence"][0]["reason"],
            "После сигнала собака предложила игру и подошла с игрушкой.",
        )
        await self.vote(
            original, value=-1, reason="Наблюдение оказалось другим: игра не началась."
        )
        frozen = (
            await self.client.get("/api/animals/observations/" + newer["id"])
        ).json()
        self.assertEqual(frozen["result"], newer["result"])
        restored = (
            await self.client.get("/api/animals/observations/" + original["id"])
        ).json()
        self.assertEqual(restored["result"], original["result"])

    async def test_feedback_is_scoped_to_species_context_and_profile(self):
        observation = await self.observe()
        await self.vote(observation)
        other_context = await self.observe(contexts=["quiet"])
        self.assertEqual(other_context["result"]["candidates"][0]["id"], "dog_arousal")
        self.assertTrue(
            all(c["bonus"] == 0 for c in other_context["result"]["candidates"])
        )
        cat = await self.observe("cat", ["cat_purr"])
        self.assertTrue(all(c["bonus"] == 0 for c in cat["result"]["candidates"]))
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (await other.get("/api/animals/workspace")).json()["adaptation"][
                    "weights"
                ],
                [],
            )

    async def test_feedback_replacement_bounds_and_reason(self):
        observation = await self.observe()
        for _ in range(3):
            reviewed = await self.vote(observation)
        self.assertEqual(reviewed["adaptation"]["feedback_count"], 1)
        self.assertEqual(reviewed["adaptation"]["weights"][0]["bonus"], 2)
        for _ in range(4):
            await self.vote(await self.observe())
        adaptation = (await self.workspace())["adaptation"]
        self.assertEqual(adaptation["weights"][0]["bonus"], 6)
        reviewed = await self.vote(
            observation,
            value=0,
            reason="Отменяю прежний вклад: наблюдение было неоднозначным.",
        )
        self.assertEqual(reviewed["adaptation"]["feedback_count"], 5)
        for value, reason in [
            (True, "Достаточно длинное описание наблюдения"),
            (1, "   коротко  "),
        ]:
            response = await self.client.put(
                "/api/animals/observations/" + observation["id"] + "/feedback",
                json={"rule_id": "dog_play", "value": value, "reason": reason},
            )
            self.assertEqual(response.status_code, 422)

    async def test_unmatched_and_foreign_rules_cannot_be_boosted(self):
        observation = await self.observe("cat", ["cat_tail_up"])
        for rule in ["cat_space", "dog_play", "unknown"]:
            response = await self.client.put(
                "/api/animals/observations/" + observation["id"] + "/feedback",
                json={
                    "rule_id": rule,
                    "value": 1,
                    "reason": "Пишу обоснование для неподдержанной гипотезы.",
                },
            )
            self.assertEqual(response.status_code, 422)

    async def test_reset_preserves_inputs_results_and_feedback_history(self):
        original = await self.observe()
        await self.vote(original)
        with_bonus = await self.observe()
        response = await self.client.post("/api/animals/adaptation/reset")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["weights"], [])
        self.assertEqual(
            response.json()["recent"][0]["reason"],
            "После сигнала собака предложила игру и подошла с игрушкой.",
        )
        state = await self.workspace()
        self.assertEqual(len(state["observations"]), 2)
        saved = (
            await self.client.get("/api/animals/observations/" + with_bonus["id"])
        ).json()
        self.assertEqual(saved["result"], with_bonus["result"])
        fresh = await self.observe()
        self.assertEqual(fresh["result"]["candidates"][0]["id"], "dog_arousal")
        self.assertTrue(all(c["bonus"] == 0 for c in fresh["result"]["candidates"]))

    async def test_persistence_after_new_app_instance(self):
        original = await self.observe(note="Историческая заметка")
        await self.vote(original)
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            cookies=self.client.cookies,
        ) as second:
            state = (await second.get("/api/animals/workspace")).json()
            self.assertEqual(state["adaptation"]["weights"][0]["bonus"], 2)
            restored = (
                await second.get("/api/animals/observations/" + original["id"])
            ).json()
            self.assertEqual(restored["result"], original["result"])
            self.assertEqual(restored["feedback"][0]["value"], 1)

    async def test_idempotent_submission_and_mismatched_retry(self):
        first = await self.observe(key="same-key123")
        second = await self.observe(key="same-key123")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len((await self.workspace())["observations"]), 1)
        response = await self.client.post(
            "/api/animals/observations",
            json={
                "client_key": "same-key123",
                "species": "dog",
                "signals": ["dog_bow"],
            },
        )
        self.assertEqual(response.status_code, 409)
        with database() as db:
            row = db.execute(
                "SELECT result FROM observations WHERE id=?", (first["id"],)
            ).fetchone()
            self.assertEqual(json.loads(row["result"]), first["result"])

    async def test_profiles_cannot_read_or_review_foreign_history(self):
        original = await self.observe()
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (
                    await other.get("/api/animals/observations/" + original["id"])
                ).status_code,
                404,
            )
            response = await other.put(
                "/api/animals/observations/" + original["id"] + "/feedback",
                json={
                    "rule_id": "dog_play",
                    "value": 1,
                    "reason": "Чужой профиль не должен влиять на наблюдение.",
                },
            )
            self.assertEqual(response.status_code, 404)
            await other.delete("/api/animals/workspace")
        self.assertEqual(len((await self.workspace())["observations"]), 1)

    async def test_full_delete_cascades_and_request_policy(self):
        original = await self.observe()
        await self.vote(original)
        self.assertEqual(
            (
                await self.client.post(
                    "/api/animals/adaptation/reset",
                    headers={"Origin": "https://evil.example"},
                )
            ).status_code,
            403,
        )
        response = await self.client.get("/api/animals/workspace")
        self.assertEqual(response.headers["cache-control"], "no-store")
        await self.client.delete("/api/animals/workspace")
        state = await self.workspace()
        self.assertEqual(state["observations"], [])
        self.assertEqual(state["adaptation"]["weights"], [])
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM feedback").fetchone()[0], 0
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM observations").fetchone()[0], 0
            )


class KnowledgeTests(unittest.TestCase):
    def test_rules_have_valid_sources_and_species_features(self):
        kb = knowledge()
        self.assertEqual(len(kb["species"]), 3)
        self.assertEqual(len(kb["sources"]), 6)
        self.assertEqual(len(kb["rules"]), 9)
        sources = {s["id"] for s in kb["sources"]}
        for rule in kb["rules"]:
            species = next(s for s in kb["species"] if s["id"] == rule["species"])
            signals = {s["id"] for s in species["signals"]}
            self.assertTrue(set(rule["support"]) <= signals)
            self.assertTrue(set(rule["against"]) <= signals)
            self.assertTrue(set(rule["source_ids"]) <= sources)

    def test_engine_does_not_mutate_knowledge_or_inputs(self):
        kb = json.dumps(knowledge(), sort_keys=True)
        data = {"species": "cat", "signals": ["cat_purr"], "contexts": [], "note": ""}
        original = json.dumps(data, sort_keys=True)
        self.assertEqual(interpret(data, {}), interpret(data, {}))
        self.assertEqual(json.dumps(knowledge(), sort_keys=True), kb)
        self.assertEqual(json.dumps(data, sort_keys=True), original)

    def test_first_schema_initialization_is_concurrent_safe(self):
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
