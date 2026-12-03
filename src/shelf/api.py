"""The read-only JSON API: GET /api/items and GET /api/items/<id>."""
from __future__ import annotations

import json
import re

from shelf import store

JSON = "application/json; charset=utf-8"
LIST = "/api/items"
ONE = re.compile(r"^/api/items/([^/]+)$")
ID = re.compile(r"^[0-9]+$")


def _item(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def _json(code: int, value) -> tuple[int, str, list]:
    return code, json.dumps(value, ensure_ascii=False), []


def handle(method: str, path: str):
    """Answer an API path as (code, body, extra headers); None when the path is not an API path.

    The code 405 comes with an empty body: the caller sends its own error page.
    """
    if path == LIST:
        if method != "GET":
            return 405, "", [("Allow", "GET")]
        return _json(200, [_item(e) for e in sorted(store.load(), key=lambda e: e["id"])])

    match = ONE.match(path)
    if match:
        if method != "GET":
            return 405, "", [("Allow", "GET")]
        segment = match.group(1)
        entry = store.get(int(segment)) if ID.match(segment) else None
        if entry is None:
            return _json(404, {"error": "not found"})
        return _json(200, _item(entry))

    return None
