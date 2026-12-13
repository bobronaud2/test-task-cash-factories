import asyncio
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from apps.retail.backend.economy import post
from apps.retail.backend.storage import database
from backend.config import Settings
from backend.main import create_app


class RetailTests(unittest.IsolatedAsyncioTestCase):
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
        self.initial = (await self.client.get("/api/retail/workspace")).json()
        self.sid = self.initial["stores"][0]["id"]

    async def asyncTearDown(self):
        await self.client.aclose()
        self.settings.stop()
        self.tmp.cleanup()

    async def state(self):
        return (await self.client.get("/api/retail/workspace")).json()

    async def act(self, kind, key=None, **data):
        payload = {"kind": kind, "client_key": key or uuid.uuid4().hex, **data}
        if kind not in ("simulate", "reset_adaptation") and "store_id" not in payload:
            payload["store_id"] = self.sid
        response = await self.client.post("/api/retail/actions", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        state = response.json()["state"]
        self.assertTrue(state["reconciliation"]["matches"])
        self.assertTrue(state["reconciliation"]["equity_matches"])
        return state

    async def network(self):
        await self.act("purchase", product_id="water", quantity=120)
        await self.act("price", product_id="water", price=13500)
        await self.act("sale", product_id="water", quantity=120)
        await self.act("simulate", days=3)
        await self.act("upgrade")
        await self.act("simulate", days=4)
        return await self.act("open_store", name="Вторая точка")

    async def test_capital_purchase_sale_cogs_and_wallet(self):
        self.assertEqual(self.initial["cash"], 1500000)
        self.assertEqual(self.initial["totals"]["capital"], 1500000)
        self.assertEqual(self.initial["totals"]["profit"], 0)
        await self.act("purchase", product_id="water", quantity=10)
        state = await self.act("sale", product_id="water", quantity=4)
        self.assertEqual(state["cash"], 1493000)
        self.assertEqual(state["totals"]["revenue"], 18000)
        self.assertEqual(state["totals"]["purchases"], 25000)
        self.assertEqual(state["totals"]["cost_of_goods"], 10000)
        self.assertEqual(state["totals"]["profit"], 8000)
        self.assertEqual(
            next(p for p in state["stores"][0]["products"] if p["id"] == "water")[
                "quantity"
            ],
            6,
        )
        state = await self.act("withdraw", amount=5000)
        self.assertEqual(state["wallet"], 5000)
        self.assertEqual(state["cash"], 1488000)
        self.assertEqual(state["totals"]["profit"], 8000)
        response = await self.client.post(
            "/api/retail/actions",
            json={
                "kind": "withdraw",
                "client_key": uuid.uuid4().hex,
                "store_id": self.sid,
                "amount": 4000,
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual((await self.state())["wallet"], 5000)

    async def test_negative_stock_capital_withdraw_and_capacity_rejected_atomically(
        self,
    ):
        cases = [
            {"kind": "sale", "product_id": "water", "quantity": 1},
            {"kind": "withdraw", "amount": 100},
            {"kind": "purchase", "product_id": "water", "quantity": 121},
        ]
        for action in cases:
            response = await self.client.post(
                "/api/retail/actions",
                json={"client_key": uuid.uuid4().hex, "store_id": self.sid, **action},
            )
            self.assertEqual(response.status_code, 409)
        state = await self.state()
        self.assertEqual(state["cash"], self.initial["cash"])
        self.assertEqual(state["totals"]["operation_count"], 1)

    async def test_insufficient_cash_and_closed_days_do_not_create_debt(self):
        for _ in range(4):
            state = await self.act("simulate", days=30)
        self.assertEqual(state["cash"], 0)
        self.assertGreater(state["last_report"]["closed_days"], 0)
        before = state["totals"]["operation_count"]
        response = await self.client.post(
            "/api/retail/actions",
            json={
                "kind": "purchase",
                "client_key": uuid.uuid4().hex,
                "store_id": self.sid,
                "product_id": "water",
                "quantity": 1,
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual((await self.state())["totals"]["operation_count"], before)

    async def test_upgrade_unlocks_goods_and_network_has_separate_cash(self):
        response = await self.client.post(
            "/api/retail/actions",
            json={
                "kind": "upgrade",
                "client_key": uuid.uuid4().hex,
                "store_id": self.sid,
            },
        )
        self.assertEqual(response.status_code, 409)
        state = await self.network()
        self.assertEqual(state["stage"], 3)
        self.assertEqual(len(state["stores"]), 2)
        target = next(s for s in state["stores"] if s["id"] != self.sid)
        self.assertEqual(target["cash"], 300000)
        self.assertEqual(len(target["products"]), 6)
        self.assertEqual(state["totals"]["capital"], 1500000)
        self.assertEqual(state["totals"]["transfers"], 0)
        self.assertEqual(state["totals"]["development"], 950000)
        self.assertTrue(all(d["factor"] == 100 for d in target["demand"]))

    async def test_transfers_are_atomic_and_do_not_change_company_cash_or_profit(self):
        state = await self.network()
        target = next(s for s in state["stores"] if s["id"] != self.sid)
        before_cash = state["cash"]
        before_profit = state["totals"]["profit"]
        state = await self.act("transfer", destination_id=target["id"], amount=100000)
        self.assertEqual(state["cash"], before_cash)
        self.assertEqual(state["totals"]["profit"], before_profit)
        self.assertEqual(
            next(s for s in state["stores"] if s["id"] == target["id"])["cash"], 400000
        )
        response = await self.client.post(
            "/api/retail/actions",
            json={
                "kind": "transfer",
                "client_key": uuid.uuid4().hex,
                "store_id": self.sid,
                "destination_id": target["id"],
                "amount": 999999999,
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual((await self.state())["cash"], before_cash)

    async def test_automation_buys_and_logs_or_skips_without_partial_order(self):
        await self.act("rule", product_id="water", enabled=True, threshold=5, target=25)
        state = await self.act("simulate", days=1)
        self.assertEqual(state["last_report"]["auto_orders"], 1)
        journal = (await self.client.get("/api/retail/operations?kind=purchase")).json()
        operation = journal["rows"][0]
        self.assertTrue(operation["metadata"]["automatic"])
        self.assertEqual(operation["quantity"], 25)
        self.assertEqual(operation["cash_after"], 1500000 - 15000 - 62500)
        self.assertGreaterEqual(
            next(p for p in state["stores"][0]["products"] if p["id"] == "water")[
                "quantity"
            ],
            0,
        )

    async def test_automation_skips_for_cash_and_capacity_with_reason(self):
        await self.act("rule", product_id="water", enabled=True, threshold=0, target=30)
        await self.act("purchase", product_id="juice", quantity=100)
        state = await self.act("simulate", days=1)
        self.assertEqual(state["last_report"]["auto_skips"], 1)
        journal = (
            await self.client.get("/api/retail/operations?kind=auto_skip")
        ).json()
        self.assertIn("места", journal["rows"][0]["note"])
        self.assertEqual(journal["rows"][0]["quantity_delta"], 0)
        # Construct a low-cash state using an ordinary logged expense.
        with database() as db:
            pid = db.execute("SELECT id FROM profiles").fetchone()[0]
            current = db.execute(
                "SELECT cash FROM stores WHERE id=?", (self.sid,)
            ).fetchone()[0]
            post(
                db,
                pid,
                self.sid,
                "test-low-cash",
                "rent",
                -(current - 20000),
                profit=-(current - 20000),
                note="Расход для проверки нехватки кассы",
            )
        await self.act(
            "rule", product_id="water", enabled=True, threshold=119, target=120
        )
        state = await self.act("simulate", days=1)
        self.assertGreater(state["last_report"]["auto_skips"], 0)
        journal = (
            await self.client.get("/api/retail/operations?kind=auto_skip")
        ).json()
        self.assertIn("денег", journal["rows"][0]["note"])

    async def test_demand_uses_unserved_requests_is_bounded_and_reset_keeps_journal(
        self,
    ):
        await self.act("purchase", product_id="water", quantity=60)
        await self.act("sale", product_id="water", quantity=60)
        state = await self.act("simulate", days=3)
        self.assertTrue(any(d["lost"] > 0 for d in state["stores"][0]["demand"]))
        self.assertTrue(
            all(75 <= d["factor"] <= 135 for d in state["stores"][0]["demand"])
        )
        self.assertTrue(any(d["factor"] != 100 for d in state["stores"][0]["demand"]))
        self.assertTrue(
            all(
                d["requested"] == d["sold"] + d["lost"]
                for d in state["stores"][0]["demand"]
            )
        )
        operations = (await self.client.get("/api/retail/operations?limit=100")).json()[
            "rows"
        ]
        before = state
        state = await self.act("reset_adaptation")
        self.assertTrue(
            all(
                d["factor"] == 100 and d["requested"] == 0
                for d in state["stores"][0]["demand"]
            )
        )
        self.assertEqual(state["cash"], before["cash"])
        self.assertEqual(state["day"], before["day"])
        self.assertEqual(
            (await self.client.get("/api/retail/operations?limit=100")).json()["rows"],
            operations,
        )

    async def test_prices_are_validated_and_old_sales_keep_prices(self):
        await self.act("purchase", product_id="water", quantity=2)
        await self.act("sale", product_id="water", quantity=1)
        old = (await self.client.get("/api/retail/operations?kind=sale")).json()[
            "rows"
        ][0]
        await self.act("price", product_id="water", price=9000)
        state = await self.act("sale", product_id="water", quantity=1)
        sales = (await self.client.get("/api/retail/operations?kind=sale")).json()[
            "rows"
        ]
        self.assertEqual(sales[1], old)
        self.assertEqual(sales[0]["amount"], 9000)
        self.assertEqual(state["totals"]["cost_of_goods"], 5000)
        for price in (100, 999999):
            response = await self.client.post(
                "/api/retail/actions",
                json={
                    "kind": "price",
                    "client_key": uuid.uuid4().hex,
                    "store_id": self.sid,
                    "product_id": "water",
                    "price": price,
                },
            )
            self.assertEqual(response.status_code, 409)

    async def test_bulk_stream_pagination_search_and_filtered_totals(self):
        await self.network()
        state = await self.act("simulate", days=30)
        self.assertGreater(state["totals"]["operation_count"], 500)
        first = (await self.client.get("/api/retail/operations?limit=25&page=1")).json()
        second = (
            await self.client.get("/api/retail/operations?limit=25&page=2")
        ).json()
        self.assertEqual(len(first["rows"]), 25)
        self.assertTrue(
            set(r["id"] for r in first["rows"]).isdisjoint(
                r["id"] for r in second["rows"]
            )
        )
        water = (
            await self.client.get("/api/retail/operations?q=ВОДА&kind=sale")
        ).json()
        self.assertTrue(all(r["product_id"] == "water" for r in water["rows"]))
        self.assertGreater(water["summary"]["count"], 0)
        nothing = (
            await self.client.get("/api/retail/operations?q=%25_unlikely")
        ).json()
        self.assertEqual(nothing["summary"]["count"], 0)
        day0 = (
            await self.client.get("/api/retail/operations?start=0&end=0&kind=sale")
        ).json()
        self.assertEqual(day0["summary"]["cash_delta"], 1620000)
        self.assertEqual(day0["summary"]["profit"], 1320000)

    async def test_concurrent_sales_cannot_sell_last_unit_twice(self):
        await self.act("purchase", product_id="water", quantity=1)

        async def sale():
            return await self.client.post(
                "/api/retail/actions",
                json={
                    "kind": "sale",
                    "client_key": uuid.uuid4().hex,
                    "store_id": self.sid,
                    "product_id": "water",
                    "quantity": 1,
                },
            )

        results = await asyncio.gather(sale(), sale())
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        state = await self.state()
        self.assertTrue(state["reconciliation"]["matches"])
        self.assertEqual(state["cash"], 1502000)
        self.assertEqual(state["totals"]["revenue"], 4500)

    async def test_idempotency_for_operations_simulation_and_reset(self):
        first = await self.act(
            "purchase", key="same-key123", product_id="water", quantity=10
        )
        again = await self.act(
            "purchase", key="same-key123", product_id="water", quantity=10
        )
        self.assertEqual(first, again)
        first = await self.act("simulate", key="same-days123", days=3)
        again = await self.act("simulate", key="same-days123", days=3)
        self.assertEqual(first, again)
        first = await self.act("reset_adaptation", key="same-reset123")
        again = await self.act("reset_adaptation", key="same-reset123")
        self.assertEqual(first["epoch"], again["epoch"])
        response = await self.client.post(
            "/api/retail/actions",
            json={"kind": "simulate", "client_key": "same-days123", "days": 7},
        )
        self.assertEqual(response.status_code, 409)

    async def test_progress_persists_after_new_app_instance(self):
        state = await self.network()
        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://test",
            cookies=self.client.cookies,
        ) as second:
            self.assertEqual((await second.get("/api/retail/workspace")).json(), state)

    async def test_profiles_cannot_use_foreign_shops_or_see_foreign_journal(self):
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        ) as other:
            self.assertEqual(
                (
                    await other.get("/api/retail/operations?store_id=" + self.sid)
                ).status_code,
                404,
            )
            response = await other.post(
                "/api/retail/actions",
                json={
                    "kind": "purchase",
                    "store_id": self.sid,
                    "product_id": "water",
                    "quantity": 1,
                    "client_key": uuid.uuid4().hex,
                },
            )
            self.assertEqual(response.status_code, 404)
            state = (await other.get("/api/retail/workspace")).json()
            self.assertNotEqual(state["stores"][0]["id"], self.sid)

    async def test_validation_does_not_allow_fractional_money_or_days(self):
        for data in [
            {"kind": "simulate", "days": 31},
            {"kind": "simulate", "days": True},
            {
                "kind": "sale",
                "store_id": self.sid,
                "product_id": "water",
                "quantity": 1.5,
            },
            {"kind": "withdraw", "store_id": self.sid, "amount": 1.1},
            {"kind": "purchase", "store_id": "", "product_id": "water", "quantity": 1},
        ]:
            response = await self.client.post(
                "/api/retail/actions", json={"client_key": uuid.uuid4().hex, **data}
            )
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual((await self.state())["totals"]["operation_count"], 1)

    async def test_new_game_cascades_and_origin_policy(self):
        await self.act("purchase", product_id="water", quantity=20)
        self.assertEqual(
            (
                await self.client.post(
                    "/api/retail/actions",
                    json={
                        "kind": "simulate",
                        "days": 1,
                        "client_key": uuid.uuid4().hex,
                    },
                    headers={"Origin": "https://evil.example"},
                )
            ).status_code,
            403,
        )
        await self.client.delete("/api/retail/workspace")
        state = await self.state()
        self.assertEqual(state["day"], 0)
        self.assertEqual(state["cash"], 1500000)
        self.assertEqual(state["totals"]["operation_count"], 1)
        with database() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM commands").fetchone()[0], 0
            )


class BootstrapTests(unittest.TestCase):
    def test_first_schema_initialization_handles_concurrent_requests(self):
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
