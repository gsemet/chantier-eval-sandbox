"""Renders the hand-written templates. Every value is escaped here, once."""
from __future__ import annotations

from collections import Counter
from html import escape
from pathlib import Path
from string import Template

from shelf import __version__
from shelf.models import STATUSES

TEMPLATES = Path(__file__).parent / "templates"
FILTERS = (("", "All"), ("to-read", "To read"), ("reading", "Reading"), ("done", "Done"))


def _template(name: str) -> Template:
    return Template((TEMPLATES / name).read_text(encoding="utf-8"))


def page(title: str, body: str) -> str:
    return _template("base.html").substitute(title=escape(title), body=body, version=escape(__version__))


def _filters(current: str) -> str:
    links = []
    for status, label in FILTERS:
        href = f"/?status={status}" if status else "/"
        mark = ' aria-current="page"' if status == current else ""
        links.append(f'      <a href="{href}"{mark}>{label}</a>')
    return "\n".join(links)


def index(items: list[dict], error: str = "", values: dict | None = None, status: str = "") -> str:
    values = values or {}
    if status:
        items = [i for i in items if i["status"] == status]
    empty = "No items with this status." if status else "Nothing on the shelf yet."
    rows = "\n".join(
        f'<li><a href="/items/{i["id"]}">{escape(i["title"])}</a> '
        f'<span class="status">{escape(i["status"])}</span> '
        f'<span class="added">{escape(i["added"])}</span></li>'
        for i in items
    ) or f'<li class="empty">{empty}</li>'
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    body = _template("index.html").substitute(
        filters=_filters(status),
        rows=rows,
        error=message,
        title_value=escape(values.get("title", ""), quote=True),
        url_value=escape(values.get("url", ""), quote=True),
    )
    return page("shelf", body)


def stats(items: list[dict]) -> str:
    counts = Counter(i["status"] for i in items)
    body = _template("stats.html").substitute(
        to_read=counts["to-read"],
        reading=counts["reading"],
        done=counts["done"],
        total=len(items),
    )
    return page("Statistics", body)


def item(entry: dict) -> str:
    url = entry.get("url") or ""
    link = f'<p><a href="{escape(url, quote=True)}">{escape(url)}</a></p>' if url else ""
    options = "\n".join(
        f'<option value="{s}"{" selected" if s == entry["status"] else ""}>{s}</option>' for s in STATUSES
    )
    body = _template("item.html").substitute(
        id=entry["id"],
        title=escape(entry["title"]),
        link=link,
        status=escape(entry["status"]),
        added=escape(entry["added"]),
        options=options,
    )
    return page(entry["title"], body)


def edit(item_id: int, values: dict, error: str = "") -> str:
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    body = _template("edit.html").substitute(
        id=item_id,
        error=message,
        title_value=escape(values.get("title", ""), quote=True),
        url_value=escape(values.get("url", ""), quote=True),
    )
    return page("Edit an item", body)


def error(status: int, message: str) -> str:
    body = _template("error.html").substitute(status=status, message=escape(message))
    return page(f"{status} {message}", body)
