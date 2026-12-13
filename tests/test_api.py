import unittest
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.main import create_app


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://test"
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_application_health(self):
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "stage": "ready"})

    async def test_modules_have_independent_routes(self):
        for slug in ("calendar", "quizzes", "companion", "animals", "retail"):
            with self.subTest(slug=slug):
                response = await self.client.get(f"/api/{slug}/health")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["app"], slug)
                self.assertEqual(response.json()["stage"], "ready")

    async def test_unknown_api_is_not_a_frontend_page(self):
        response = await self.client.get("/api/missing")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.headers["content-type"], "application/json")

    async def test_unknown_business_route_is_not_implemented(self):
        self.assertEqual(
            (await self.client.post("/api/retail/not-a-route", json={})).status_code,
            404,
        )

    def test_settings_validate_port(self):
        for port in ("0", "65536", "invalid"):
            with self.subTest(port=port), patch.dict("os.environ", {"PORT": port}):
                with self.assertRaises(ValueError):
                    Settings.from_environment()

    def test_settings_read_overrides(self):
        with patch.dict(
            "os.environ",
            {"HOST": "0.0.0.0", "PORT": "9000", "DATA_DIR": "/tmp/five-ideas-test"},
        ):
            settings = Settings.from_environment()
        self.assertEqual(settings.host, "0.0.0.0")
        self.assertEqual(settings.port, 9000)
        self.assertEqual(str(settings.data_dir), "/tmp/five-ideas-test")
