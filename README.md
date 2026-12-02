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
| GET | `/` | The list of items (title linked to its page, status, date added), a filter nav (All, To read, Reading, Done) and the add form. Query parameter `status` (`to-read`, `reading` or `done`) lists only the items with that status; absent or empty lists all; any other value gets 400 with `Unknown status: <value>`. A filter that matches nothing shows `No items with this status.` |
| POST | `/items` | Adds an item from the form (`title`, `url`). On success: 303 to `/`. On invalid input: 400, the list page again with the error message and the values entered |
| GET | `/items/<id>` | The item's page; 404 page if unknown |
| POST | `/items/<id>/status` | Sets `status` from the form. 303 to the item's page; 400 on an unknown status; 404 on an unknown item |
| POST | `/items/<id>/delete` | Deletes the item. 303 to `/`; 404 page if unknown. A `GET` gets 405 |
| GET | `/items/<id>/edit` | The edit page: a form with the item's current `title` and `url`; 404 page if unknown. The item's page links to it (`Edit`) |
| POST | `/items/<id>/edit` | Changes the item's `title` and `url` from the form, validated as when adding (status and date added stay). On success: 303 to the item's page. On invalid input: 400, the edit page again with the error message and the values entered, nothing saved; 404 on an unknown item |
| GET | `/stats` | The statistics page: a table with the number of items to read, reading and done, and the total |
| GET | `/static/style.css` | The stylesheet |
| GET | `/healthz` | `{"status": "ok", "version": "<version>"}` as JSON |
| GET | `/api/items` | All items as a JSON array in id order. Each item has `id`, `title`, `url` (`null` when it has none), `status` and `added`. Titles are given as entered, not HTML-escaped |
| GET | `/api/items/<id>` | One item as a JSON object; 404 with `{"error": "not found"}` as JSON if the id is unknown |

Any other path gets the 404 page, except an unknown `/api/items/<id>`, which gets the JSON 404 above.
A known path with the wrong method gets 405 (with an `Allow` header).

## Data

The items live in a JSON file: the path in the `SHELF_DATA` environment variable, else
`shelf.json` in the current folder. A missing file is an empty shelf. The file is
`{"next_id": N, "items": [...]}`; an older file that is a bare list of items is still read, and
is rewritten in this layout on the next change.

An id is never given twice: `next_id` is the id the next item gets, it only grows, and deleting
an item does not lower it.

An item has an `id`, a `title` (1 to 200 characters), an optional `url` (starting with `http://`
or `https://`), a `status` (`to-read`, `reading` or `done`) and the date it was `added`.
