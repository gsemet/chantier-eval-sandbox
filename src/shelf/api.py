"""The JSON representation of the items. Values are given as stored: JSON is not HTML."""
from __future__ import annotations

import json

CONTENT_TYPE = "application/json; charset=utf-8"


def _represent(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,  # the store keeps "" for no link
        "status": entry["status"],
        "added": entry["added"],
    }


def items(entries: list[dict]) -> str:
    return json.dumps([_represent(e) for e in sorted(entries, key=lambda e: e["id"])])


def item(entry: dict) -> str:
    return json.dumps(_represent(entry))


def not_found() -> str:
    return json.dumps({"error": "not found"})
