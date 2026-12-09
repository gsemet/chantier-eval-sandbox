"""The items as JSON. Values are given as entered, never HTML-escaped."""
from __future__ import annotations

import json

CONTENT_TYPE = "application/json; charset=utf-8"


def _object(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def items(entries: list[dict]) -> str:
    return json.dumps([_object(e) for e in sorted(entries, key=lambda e: e["id"])])


def item(entry: dict) -> str:
    return json.dumps(_object(entry))


def not_found() -> str:
    return json.dumps({"error": "not found"})
