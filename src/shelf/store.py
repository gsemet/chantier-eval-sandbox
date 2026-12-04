"""The items, kept in a JSON file: the path in SHELF_DATA, else shelf.json here."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from shelf.models import DEFAULT_STATUS


def data_path() -> Path:
    return Path(os.environ.get("SHELF_DATA") or "shelf.json")


def _next_after(items: list[dict]) -> int:
    return max((i["id"] for i in items), default=0) + 1


def _read() -> dict:
    """The file's content: the items, and the next id to give (never one given before)."""
    path = data_path()
    if not path.exists():
        return {"next_id": 1, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):  # a 0.1.0 file, a bare list: nothing was ever deleted from it
        return {"next_id": _next_after(data), "items": data}
    return data


def load() -> list[dict]:
    return _read()["items"]


def save(items: list[dict]) -> None:
    """Write the items. The next id never goes down: the id of a removed item stays used."""
    data = {"next_id": max(_read()["next_id"], _next_after(items)), "items": items}
    path = data_path()
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def add(title: str, url: str = "") -> dict:
    data = _read()
    item = {
        "id": data["next_id"],
        "title": title,
        "url": url,
        "status": DEFAULT_STATUS,
        "added": datetime.date.today().isoformat(),
    }
    save([*data["items"], item])
    return item


def get(item_id: int) -> dict | None:
    return next((i for i in load() if i["id"] == item_id), None)


def edit(item_id: int, title: str, url: str) -> dict | None:
    items = load()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["title"] = title
    item["url"] = url
    save(items)
    return item


def set_status(item_id: int, status: str) -> dict | None:
    items = load()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["status"] = status
    save(items)
    return item


def delete(item_id: int) -> bool:
    """Remove the item; False when there is none. Its id stays used."""
    items = load()
    kept = [i for i in items if i["id"] != item_id]
    if len(kept) == len(items):
        return False
    save(kept)
    return True
