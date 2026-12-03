"""The JSON representation of the items. JSON is not HTML: nothing is HTML-escaped."""
from __future__ import annotations

import json

CONTENT_TYPE = "application/json; charset=utf-8"


def _representation(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],  # stored as YYYY-MM-DD
    }


def item(entry: dict) -> str:
    return json.dumps(_representation(entry))


def items(entries: list[dict]) -> str:
    """All the items, in id order."""
    return json.dumps([_representation(e) for e in sorted(entries, key=lambda e: e["id"])])


def not_found() -> str:
    return json.dumps({"error": "not found"})
