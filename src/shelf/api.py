"""The JSON view of the items. Text is given as entered, never HTML-escaped."""
from __future__ import annotations

import json

JSON = "application/json; charset=utf-8"


def item(entry: dict) -> dict:
    return {
        "id": entry["id"],
        "title": entry["title"],
        "url": entry.get("url") or None,
        "status": entry["status"],
        "added": entry["added"],
    }


def items(entries: list[dict]) -> str:
    return json.dumps([item(e) for e in sorted(entries, key=lambda e: e["id"])], ensure_ascii=False)


def one(entry: dict) -> str:
    return json.dumps(item(entry), ensure_ascii=False)


def not_found() -> str:
    return json.dumps({"error": "not found"})
