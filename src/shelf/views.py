"""Renders the hand-written templates. Every value is escaped here, once."""
from __future__ import annotations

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


def _filter_links(current: str) -> str:
    links = []
    for status, label in FILTERS:
        href = f"/?status={status}" if status else "/"
        mark = ' aria-current="page"' if status == current else ""
        links.append(f'<a href="{href}"{mark}>{label}</a>')
    return "\n".join(links)


def index(items: list[dict], error: str = "", values: dict | None = None, status: str = "") -> str:
    """The list page; `status` is a known status to filter on, or empty for all items."""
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
        filters=_filter_links(status),
        rows=rows,
        error=message,
        title_value=escape(values.get("title", ""), quote=True),
        url_value=escape(values.get("url", ""), quote=True),
    )
    return page("shelf", body)


def stats(items: list[dict]) -> str:
    """The statistics page: the count of items per status, then the total."""
    counts = [(label, sum(i["status"] == status for i in items)) for status, label in FILTERS if status]
    counts.append(("Total", len(items)))
    rows = "\n".join(f"<tr><th>{label}</th><td>{count}</td></tr>" for label, count in counts)
    return page("Statistics", _template("stats.html").substitute(rows=rows))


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


def edit(entry: dict, error: str = "", values: dict | None = None) -> str:
    """The edit form: the item's current values, or the values entered when they are invalid."""
    values = entry if values is None else values
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    body = _template("edit.html").substitute(
        id=entry["id"],
        error=message,
        title_value=escape(values.get("title", ""), quote=True),
        url_value=escape(values.get("url") or "", quote=True),
    )
    return page(f"Edit: {entry['title']}", body)


def error(status: int, message: str) -> str:
    body = _template("error.html").substitute(status=status, message=escape(message))
    return page(f"{status} {message}", body)
