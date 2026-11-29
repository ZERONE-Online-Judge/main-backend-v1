"""Read-only ASGI API for the public service hub."""

import json
from pathlib import Path


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
CATALOG_BODY = encode({"data": CATALOG})
ROUTES = {
    "/api/main/v1/health": (encode({"data": {"status": "ok"}}), b"no-store"),
    "/api/main/v1/catalog": (CATALOG_BODY, b"public, max-age=300"),
}


async def app(scope, receive, send):
    if scope["type"] != "http":
        raise ValueError("Only HTTP requests are supported")

    route = ROUTES.get(scope["path"])
    headers = [(b"content-type", b"application/json; charset=utf-8")]
    method = scope["method"]
    if route is None:
        status, body, cache_control = 404, encode({"error": "not_found"}), b"no-store"
    elif method not in {"GET", "HEAD"}:
        status, body, cache_control = 405, encode({"error": "method_not_allowed"}), b"no-store"
        headers.append((b"allow", b"GET, HEAD"))
    else:
        status, (body, cache_control) = 200, route

    headers.extend([
        (b"cache-control", cache_control),
        (b"content-length", str(len(body)).encode("ascii")),
    ])
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": b"" if method == "HEAD" else body})
