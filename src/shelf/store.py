"""The items, kept in a JSON file: the path in SHELF_DATA, else shelf.json here."""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from shelf.models import DEFAULT_STATUS


def data_path() -> Path:
    return Path(os.environ.get("SHELF_DATA") or "shelf.json")


def _read() -> tuple[int, list[dict]]:
    """The next id and the items. A legacy file (a bare list) has next id = highest id + 1."""
    path = data_path()
    if not path.exists():
        return 1, []
    document = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(document, list):
        return max((i["id"] for i in document), default=0) + 1, document
    return document["next_id"], document["items"]


def _write(next_id: int, items: list[dict]) -> None:
    path = data_path()
    temporary = path.with_name(path.name + ".tmp")
    document = {"next_id": next_id, "items": items}
    temporary.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load() -> list[dict]:
    return _read()[1]


def add(title: str, url: str = "") -> dict:
    next_id, items = _read()
    # Never below the highest id present, so a hand-edited file cannot make an id come twice.
    item_id = max(next_id, max((i["id"] for i in items), default=0) + 1)
    item = {
        "id": item_id,
        "title": title,
        "url": url,
        "status": DEFAULT_STATUS,
        "added": datetime.date.today().isoformat(),
    }
    _write(item_id + 1, [*items, item])
    return item


def get(item_id: int) -> dict | None:
    return next((i for i in load() if i["id"] == item_id), None)


def set_status(item_id: int, status: str) -> dict | None:
    next_id, items = _read()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["status"] = status
    _write(next_id, items)
    return item


def delete(item_id: int) -> bool:
    """Remove the item; the next id is kept, so its id is never given again. False if unknown."""
    next_id, items = _read()
    kept = [i for i in items if i["id"] != item_id]
    if len(kept) == len(items):
        return False
    _write(next_id, kept)
    return True


def update(item_id: int, title: str, url: str) -> dict | None:
    next_id, items = _read()
    item = next((i for i in items if i["id"] == item_id), None)
    if item is None:
        return None
    item["title"] = title
    item["url"] = url
    _write(next_id, items)
    return item
