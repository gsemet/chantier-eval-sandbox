# shelf

shelf is a small reading list served on the web. The backend uses the Python standard library
only, and the pages are hand-written HTML. It runs with [uv](https://docs.astral.sh/uv/).

This repository is chantier's eval sandbox: its `main` is reset by chantier's eval kit, so pull
requests and releases here do not last.

## Run

```bash
uv run python -m shelf              # http://127.0.0.1:8000
uv run python -m shelf --host 0.0.0.0 --port 9000
```

## Test

```bash
uv run pytest -q -x                 # fast
uv run --locked pytest -q           # the CI's command
```

## Routes

| Method | Path | Does |
| --- | --- | --- |
| GET | `/` | The list of items (title linked to its page, status, date added) and the add form, with a `nav.filters` of four links (All, To read, Reading, Done). Query parameter `status`: `to-read`, `reading` or `done` lists only the items with that status (a filter that matches nothing shows `No items with this status.`); absent or empty lists all items; any other value gets 400 with `Unknown status: <value>` |
| POST | `/items` | Adds an item from the form (`title`, `url`). On success: 303 to `/`. On invalid input: 400, the list page again with the error message and the values entered |
| GET | `/items/<id>` | The item's page; 404 page if unknown |
| GET | `/items/<id>/edit` | The edit form of an item, with its current title and link; 404 page if unknown |
| POST | `/items/<id>/edit` | Saves `title` and `url` (checked as when adding, trimmed); status and date added are kept. 303 to the item's page; 400 on invalid input (the edit page again with the error message and the values entered, nothing saved); 404 on an unknown item |
| POST | `/items/<id>/status` | Sets `status` from the form. 303 to the item's page; 400 on an unknown status; 404 on an unknown item |
| POST | `/items/<id>/delete` | Deletes the item. 303 to `/`; 404 page if unknown. An id is never given twice, the deleted one included |
| GET | `/static/style.css` | The stylesheet |
| GET | `/api/items` | All items as a JSON array in id order (`application/json; charset=utf-8`). Each item has `id` (integer), `title`, `url` (`null` when the item has none), `status` and `added` (`YYYY-MM-DD`); titles are given as entered, not HTML-escaped |
| GET | `/api/items/<id>` | That item as a JSON object; any single segment that is not an existing id gets 404 with `{"error": "not found"}` as JSON |
| GET | `/stats` | The statistics page: `<h1>Statistics</h1>` and a `table.stats` of four rows (To read, Reading, Done, Total), each a label and a count; an empty shelf shows four zeros. Any other method gets 405 with `Allow: GET` |
| GET | `/healthz` | `{"status": "ok", "version": "<version>"}` as JSON |

Any other path gets the 404 page. A known path with the wrong method gets 405.

## Data

The items live in a JSON file: the path in the `SHELF_DATA` environment variable, else
`shelf.json` in the current folder. A missing file is an empty shelf.

The file is an object, `{"next_id": N, "items": [...]}`: `next_id` is the id the next item gets, and
it never goes down, so a deleted item's id is not reused. A file written by shelf 0.1.0 (a bare
list of items) is still read, and rewritten in the new layout at the next change; a file in the new
layout cannot be read by the older code.

An item has an `id`, a `title` (1 to 200 characters), an optional `url` (starting with `http://`
or `https://`), a `status` (`to-read`, `reading` or `done`) and the date it was `added`.
