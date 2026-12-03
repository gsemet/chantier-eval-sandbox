"""The items, kept in a JSON file: the path in SHELF_DATA, else shelf.json here."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from shelf.models import DEFAULT_STATUS


def data_path() -> Path:
    return Path(os.environ.get("SHELF_DATA") or "shelf.json")


def _state() -> tuple[list[dict], int]:
    """The items and the next id. An old file (a bare list) or no file still reads."""
    path = data_path()
    text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    data = json.loads(text) if text else []
    if isinstance(data, list):
        items, next_id = data, 0
    else:
        items, next_id = data.get("items", []), int(data.get("next_id", 0))
    return items, max(next_id, max((i["id"] for i in items), default=0) + 1)


def _write(items: list[dict], next_id: int) -> None:
    path = data_path()
    temporary = path.with_name(path.name + ".tmp")
    state = {"next_id": next_id, "items": items}
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load() -> list[dict]:
    return _state()[0]


def save(items: list[dict]) -> None:
    """Write the items and keep the next id: it never goes down."""
    _write(items, _state()[1])


def add(title: str, url: str = "") -> dict:
    items, next_id = _state()
    item = {
        "id": next_id,
        "title": title,
        "url": url,
        "status": DEFAULT_STATUS,
        "added": datetime.date.today().isoformat(),
    }
    _write([*items, item], next_id + 1)
    return item


def delete(item_id: int) -> bool:
    """Remove an item; the next id stays, so the id is never given twice."""
    items, next_id = _state()
    kept = [i for i in items if i["id"] != item_id]
    if len(kept) == len(items):
        return False
    _write(kept, next_id)
    return True


def get(item_id: int) -> dict | None:
    return next((i for i in load() if i["id"] == item_id), None)


def set_status(item_id: int, status: str) -> dict | None:
    items = load()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["status"] = status
    save(items)
    return item


def update(item_id: int, title: str, url: str) -> dict | None:
    items = load()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["title"] = title
    item["url"] = url
    save(items)
    return item
