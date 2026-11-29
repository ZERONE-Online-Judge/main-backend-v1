import json
import unittest

from zoj_main.app import app


async def request(path, method="GET"):
    events = []

    async def send(event):
        events.append(event)

    await app({"type": "http", "path": path, "method": method}, None, send)
    status = events[0]["status"]
    headers = dict(events[0]["headers"])
    return status, headers, events[1]["body"]


class MainApiTest(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_keeps_unreleased_service_without_link(self):
        status, headers, body = await request("/api/main/v1/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(headers[b"content-type"], b"application/json; charset=utf-8")
        catalog = json.loads(body)["data"]
        self.assertEqual(
            [service["id"] for service in catalog["services"]],
            ["contest", "editor", "problems"],
        )
        self.assertEqual(catalog["services"][2]["status"], "in_preparation")
        self.assertNotIn("url", catalog["services"][2])

    async def test_health_and_head(self):
        status, headers, body = await request("/api/main/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertEqual(json.loads(body), {"data": {"status": "ok"}})
        self.assertEqual(await request("/api/main/v1/health", "HEAD"), (status, headers, b""))

    async def test_unknown_path_and_write_method(self):
        status, _, _ = await request("/api/main/v1/unknown")
        self.assertEqual(status, 404)
        status, headers, _ = await request("/api/main/v1/catalog", "POST")
        self.assertEqual(status, 405)
        self.assertEqual(headers[b"allow"], b"GET, HEAD")
