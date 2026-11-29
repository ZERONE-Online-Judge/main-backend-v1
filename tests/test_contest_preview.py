from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import unittest
from unittest.mock import patch

from test_app import request
from zoj_main.contest_preview import ContestPreview, public_cards


def contest(contest_id, start, end, *, status="open", **overrides):
    return {
        "contest_id": contest_id,
        "title": f"Contest {contest_id}",
        "organization_name": "ZOJ",
        "status": status,
        "start_at": f"2026-11-{start:02}T00:00:00Z",
        "end_at": f"2026-11-{end:02}T00:00:00Z",
        "visibility": "public",
        "visibility_after_end": "public",
        **overrides,
    }


class ContestPreviewTest(unittest.IsolatedAsyncioTestCase):
    def test_orders_public_contests_by_phase_and_excludes_non_public_fields(self):
        now = datetime(2026, 11, 15, 1, tzinfo=timezone.utc)
        rows = [
            contest("late", 22, 23),
            contest("unpublished", 20, 21, status="scheduled"),
            contest("soon", 16, 17),
            contest("ended", 5, 6),
            contest("private", 18, 19, visibility="private"),
            contest("hidden-after-end", 5, 6, visibility_after_end="private"),
            contest("live", 15, 16, overview="Description", emergency_notice="Private payload"),
            contest("invalid-time", 7, 8, start_at="unknown"),
            contest("bad/id", 25, 26),
        ]
        cards = public_cards(rows, now)
        self.assertEqual([row["contest_id"] for row in cards], ["live", "soon", "late", "ended"])
        self.assertEqual([row["phase"] for row in cards], ["running", "before", "before", "ended"])
        self.assertEqual(cards[0]["url"], "https://contest.zoj.kr/contests/live")
        self.assertEqual(set(cards[0]), {
            "contest_id", "title", "organization_name", "start_at", "end_at", "phase", "url",
        })

    async def test_feed_outage_uses_empty_unavailable_response_without_stale_data(self):
        requests = []

        class FeedHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get("Authorization"), self.headers.get("Cookie")))
                body = json.dumps({"data": [contest("public-one", 2, 3)]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json" if len(requests) == 1 else "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), FeedHandler) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            thread.start()
            feed = ContestPreview(f"http://127.0.0.1:{server.server_port}")
            try:
                with patch("zoj_main.app.contest_preview", feed):
                    status, headers, body = await request("/api/main/v1/contests")
                    self.assertEqual(status, 200)
                    self.assertEqual(headers[b"cache-control"], b"no-store")
                    self.assertTrue(json.loads(body)["meta"]["available"])
                    self.assertEqual(json.loads(body)["data"][0]["contest_id"], "public-one")

                    status, _, body = await request("/api/main/v1/contests")
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(body), {"data": [], "meta": {"available": False}})
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(requests, [("/api/public/contests", None, None)] * 2)
