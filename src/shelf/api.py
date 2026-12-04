"""The items as JSON. Values are given as stored: JSON needs no HTML escaping."""
from __future__ import annotations

import json


def _public(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def items(entries: list[dict]) -> str:
    return json.dumps([_public(e) for e in sorted(entries, key=lambda e: e["id"])])


def item(entry: dict) -> str:
    return json.dumps(_public(entry))


def not_found() -> str:
    return json.dumps({"error": "not found"})
