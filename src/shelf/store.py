"""The items, kept in a JSON file: the path in SHELF_DATA, else shelf.json here."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from shelf.models import DEFAULT_STATUS


def data_path() -> Path:
    return Path(os.environ.get("SHELF_DATA") or "shelf.json")


def _min_next_id(items: list[dict]) -> int:
    return max((i["id"] for i in items), default=0) + 1


def _load_state() -> tuple[list[dict], int]:
    path = data_path()
    if not path.exists():
        return [], 1
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return raw, _min_next_id(raw)
    items = raw["items"]
    next_id = max(int(raw.get("next_id", 1)), _min_next_id(items))
    return items, next_id


def _save_state(items: list[dict], next_id: int) -> None:
    path = data_path()
    temporary = path.with_name(path.name + ".tmp")
    payload = {"next_id": max(next_id, _min_next_id(items)), "items": items}
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load() -> list[dict]:
    return _load_state()[0]


def save(items: list[dict], next_id: int | None = None) -> None:
    if next_id is None:
        _, next_id = _load_state()
    _save_state(items, next_id)


def add(title: str, url: str = "") -> dict:
    items, next_id = _load_state()
    item = {
        "id": next_id,
        "title": title,
        "url": url,
        "status": DEFAULT_STATUS,
        "added": datetime.date.today().isoformat(),
    }
    _save_state([*items, item], next_id + 1)
    return item


def get(item_id: int) -> dict | None:
    return next((i for i in load() if i["id"] == item_id), None)


def set_status(item_id: int, status: str) -> dict | None:
    items, next_id = _load_state()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["status"] = status
    _save_state(items, next_id)
    return item


def delete(item_id: int) -> dict | None:
    items, next_id = _load_state()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    _save_state([i for i in items if i["id"] != item_id], next_id)
    return item
