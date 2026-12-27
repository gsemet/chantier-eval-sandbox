"""The items as JSON. Values are given as stored: JSON, not HTML, so nothing is HTML-escaped."""
from __future__ import annotations

import json

CONTENT_TYPE = "application/json; charset=utf-8"


def _public(item: dict) -> dict:
    return {
        "id": item["id"],
        "title": item["title"],
        "url": item.get("url") or None,
        "status": item["status"],
        "added": item["added"],
    }


def index(items: list[dict]) -> str:
    return json.dumps([_public(i) for i in sorted(items, key=lambda i: i["id"])])


def item(entry: dict) -> str:
    return json.dumps(_public(entry))


def not_found() -> str:
    return json.dumps({"error": "not found"})
