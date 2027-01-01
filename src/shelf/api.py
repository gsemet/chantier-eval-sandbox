"""The items as JSON. Values are given as stored: JSON needs no HTML escaping."""
from __future__ import annotations

import json

from shelf import store

CONTENT_TYPE = "application/json; charset=utf-8"


def _public(entry: dict) -> dict:
    return {**entry, "url": entry.get("url") or None}


def items() -> tuple[int, str]:
    """Return the status code and body of the list of all items, in id order."""
    ordered = sorted(store.load(), key=lambda i: i["id"])
    return 200, json.dumps([_public(i) for i in ordered])


def item(item_id: int) -> tuple[int, str]:
    """Return the status code and body of one item."""
    entry = store.get(item_id)
    if entry is None:
        return 404, json.dumps({"error": "not found"})
    return 200, json.dumps(_public(entry))
