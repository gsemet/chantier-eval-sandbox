"""The JSON side of the API: pure helpers, standard library only."""
from __future__ import annotations

import json

JSON = "application/json; charset=utf-8"
NOT_FOUND = json.dumps({"error": "not found"})


def item_json(entry: dict) -> dict:
    """One item as the API shows it: a stored empty `url` becomes `None` (JSON null)."""
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def items_body(items: list[dict]) -> str:
    """The JSON array of all items, in id order."""
    return json.dumps([item_json(entry) for entry in sorted(items, key=lambda e: e["id"])])


def item_body(entry: dict) -> str:
    """The JSON object of one item."""
    return json.dumps(item_json(entry))
