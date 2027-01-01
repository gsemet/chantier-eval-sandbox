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
| GET | `/` | The list of items (title linked to its page, status, date added), links to filter it by status, and the add form. Query parameter `status` (`to-read`, `reading` or `done`): only the items with that status; absent or empty: all items; any other value: 400 with `Unknown status: <value>` |
| GET | `/stats` | The statistics page: the number of items to read, reading, done, and in total |
| POST | `/items` | Adds an item from the form (`title`, `url`). On success: 303 to `/`. On invalid input: 400, the list page again with the error message and the values entered |
| GET | `/items/<id>` | The item's page; 404 page if unknown |
| POST | `/items/<id>/status` | Sets `status` from the form. 303 to the item's page; 400 on an unknown status; 404 on an unknown item |
| GET | `/items/<id>/edit` | The edit form, holding the item's title and link; 404 page if unknown |
| POST | `/items/<id>/edit` | Saves `title` and `url` from the form, validated as when adding; status and date added stay. On success: 303 to the item's page. On invalid input: 400, the edit page again with the error message and the values entered; 404 on an unknown item |
| POST | `/items/<id>/delete` | Removes the item. 303 to `/`; 404 page on an unknown item |
| GET | `/api/items` | All items as a JSON array, in id order: `id`, `title` (not HTML-escaped), `url` (`null` when none), `status`, `added` (`YYYY-MM-DD`) |
| GET | `/api/items/<id>` | That item as a JSON object; 404 with `{"error": "not found"}` if unknown |
| GET | `/static/style.css` | The stylesheet |
| GET | `/healthz` | `{"status": "ok", "version": "<version>"}` as JSON |

Any other path gets the 404 page. A known path with the wrong method gets 405.

## Data

The items live in a JSON file: the path in the `SHELF_DATA` environment variable, else
`shelf.json` in the current folder. A missing file is an empty shelf. The file also keeps the next
id, so the id of a deleted item is never given again.

An item has an `id`, a `title` (1 to 200 characters), an optional `url` (starting with `http://`
or `https://`), a `status` (`to-read`, `reading` or `done`) and the date it was `added`.
