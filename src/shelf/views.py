"""Renders the hand-written templates. Every value is escaped here, once."""
from __future__ import annotations

from html import escape
from pathlib import Path
from string import Template

from shelf import __version__
from shelf.models import STATUSES

TEMPLATES = Path(__file__).parent / "templates"


def _template(name: str) -> Template:
    return Template((TEMPLATES / name).read_text(encoding="utf-8"))


def page(title: str, body: str) -> str:
    return _template("base.html").substitute(title=escape(title), body=body, version=escape(__version__))


FILTERS = (
    ("All", "", "/"),
    ("To read", "to-read", "/?status=to-read"),
    ("Reading", "reading", "/?status=reading"),
    ("Done", "done", "/?status=done"),
)


def _filters(status: str) -> str:
    current = ' aria-current="page"'
    links = "\n".join(
        f'      <a href="{href}"{current if value == status else ""}>{label}</a>'
        for label, value, href in FILTERS
    )
    return f'<nav class="filters">\n{links}\n    </nav>'


def index(items: list[dict], error: str = "", values: dict | None = None, status: str = "") -> str:
    """The list page. `status` is the current filter ("" for all); the caller has validated it."""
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
    values = values if values is not None else {"title": entry["title"], "url": entry.get("url") or ""}
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    body = _template("edit.html").substitute(
        id=entry["id"],
        error=message,
        title_value=escape(values.get("title", ""), quote=True),
        url_value=escape(values.get("url", ""), quote=True),
    )
    return page(f'Edit {entry["title"]}', body)


STATUS_LABELS = {"to-read": "To read", "reading": "Reading", "done": "Done"}


def stats(items: list[dict]) -> str:
    counts = [(STATUS_LABELS[s], sum(1 for i in items if i["status"] == s)) for s in STATUSES]
    counts.append(("Total", len(items)))
    rows = "\n".join(f"<tr><th>{label}</th><td>{count}</td></tr>" for label, count in counts)
    body = _template("stats.html").substitute(rows=rows)
    return page("Statistics", body)


def error(status: int, message: str) -> str:
    body = _template("error.html").substitute(status=status, message=escape(message))
    return page(f"{status} {message}", body)
