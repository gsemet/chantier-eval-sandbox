"""The JSON view of the items. Titles are given as entered: JSON is not HTML, nothing is HTML-escaped."""
from __future__ import annotations

import json
import re

from shelf import store

JSON = "application/json; charset=utf-8"
ITEM = re.compile(r"^/api/items/(\d+)$")


def _body(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _public(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def matches(path: str) -> bool:
    return path == "/api/items" or ITEM.match(path) is not None


def handle(method: str, path: str) -> tuple[int, str, list[tuple[str, str]]]:
    """Answer a request on a path for which `matches` is true: the status, the JSON body and extra headers."""
    if method != "GET":
        return 405, _body({"error": "method not allowed"}), [("Allow", "GET")]
    if path == "/api/items":
        return 200, _body([_public(i) for i in sorted(store.load(), key=lambda i: i["id"])]), []
    entry = store.get(int(ITEM.match(path).group(1)))
    if entry is None:
        return 404, _body({"error": "not found"}), []
    return 200, _body(_public(entry)), []
