"""Project anonymous Contest API data into the Main page preview."""

import asyncio
from datetime import datetime, timezone
from http.client import HTTPException
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


CONTEST_ORIGIN = "https://contest.zoj.kr"
ENDED_STATUSES = {"ended", "finalized", "archived"}
VISIBLE_STATUSES = {"open", "running", *ENDED_STATUSES}
PHASE_ORDER = {"running": 0, "before": 1, "ended": 2}
MAX_RESPONSE = 4 * 1024 * 1024
CONTEST_ID = re.compile(r"[A-Za-z0-9_-]{1,120}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def parse_schedule(value):
    if not isinstance(value, str):
        raise ValueError("Expected a schedule timestamp")
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(timezone.utc)


def public_cards(records, now):
    cards = []
    for record in records:
        if not isinstance(record, dict):
            continue
        contest_id = record.get("contest_id")
        title = record.get("title")
        status = record.get("status")
        if not (
            isinstance(contest_id, str) and CONTEST_ID.fullmatch(contest_id)
            and isinstance(title, str) and title.strip()
            and isinstance(status, str) and status in VISIBLE_STATUSES
        ):
            continue
        try:
            start = parse_schedule(record.get("start_at"))
            end = parse_schedule(record.get("end_at"))
        except (ValueError, OverflowError):
            continue
        if end < start:
            continue

        ended = status in ENDED_STATUSES or end <= now
        visibility = "visibility_after_end" if ended else "visibility"
        if record.get(visibility) != "public":
            continue
        phase = "ended" if ended else "before" if start > now else "running"
        organizer = record.get("organization_name")
        card = {
            "contest_id": contest_id,
            "title": title.strip(),
            "organization_name": organizer.strip() if isinstance(organizer, str) else "",
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "phase": phase,
            "url": f"{CONTEST_ORIGIN}/contests/{contest_id}",
        }
        order = start.timestamp() if phase == "before" else -start.timestamp()
        cards.append((PHASE_ORDER[phase], order, card))

    cards.sort(key=lambda item: item[:2])
    return [card for _, _, card in cards[:4]]


class ContestPreview:
    def __init__(self, origin: str):
        url = urlsplit(origin)
        if (
            url.scheme not in {"http", "https"} or not url.hostname
            or url.username or url.password or url.path not in {"", "/"}
            or url.query or url.fragment
        ):
            raise ValueError("MAIN_CONTEST_API_ORIGIN must be an HTTP(S) origin")
        self.url = origin.rstrip("/") + "/api/public/contests"
        self.pending = None

    def load(self):
        opener = build_opener(ProxyHandler({}), NoRedirect())
        request = Request(self.url, headers={"Accept": "application/json"})
        try:
            with opener.open(request, timeout=2.0) as response:
                if response.headers.get_content_type() != "application/json":
                    return None
                body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                return None
            feed = json.loads(body)
        except (OSError, ValueError, HTTPException):
            return None
        if not isinstance(feed, dict) or not isinstance(feed.get("data"), list):
            return None
        return public_cards(feed["data"], datetime.now(timezone.utc))

    async def read(self):
        # Each published list can change, including withdrawal of public access.
        # Share in-flight requests without retaining old responses.
        if self.pending is None or self.pending.done():
            self.pending = asyncio.create_task(asyncio.to_thread(self.load))
        try:
            cards = await asyncio.wait_for(asyncio.shield(self.pending), timeout=2.5)
        except TimeoutError:
            cards = None
        return {"data": cards or [], "meta": {"available": cards is not None}}


contest_preview = ContestPreview(os.environ.get("MAIN_CONTEST_API_ORIGIN", CONTEST_ORIGIN))
