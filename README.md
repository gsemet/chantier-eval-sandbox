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
| GET | `/` | The list of items (title linked to its page, status, date added), the filter links and the add form. `?status=<s>` (`to-read`, `reading` or `done`) shows only the items with that status; absent or empty shows all; 400 on any other value |
| POST | `/items` | Adds an item from the form (`title`, `url`). On success: 303 to `/`. On invalid input: 400, the list page again with the error message and the values entered |
| GET | `/stats` | The statistics page: the number of items To read, Reading, Done, and the Total |
| GET | `/items/<id>` | The item's page; 404 page if unknown |
| POST | `/items/<id>/status` | Sets `status` from the form. 303 to the item's page; 400 on an unknown status; 404 on an unknown item |
| POST | `/items/<id>/delete` | Removes the item. 303 to `/`; 404 on an unknown item |
| GET | `/items/<id>/edit` | The form to edit the item's `title` and `url`, holding the current values; 404 page if unknown |
| POST | `/items/<id>/edit` | Saves `title` and `url` from the form, validated as when adding. On success: 303 to the item's page. On invalid input: 400, the edit page again with the error message and the values entered; 404 on an unknown item |
| GET | `/api/items` | All items as a JSON array in id order, each with `id`, `title`, `url` (`null` when none), `status` and `added` (`YYYY-MM-DD`) |
| GET | `/api/items/<id>` | That item as a JSON object; 404 with `{"error": "not found"}` if unknown |
| GET | `/static/style.css` | The stylesheet |
| GET | `/healthz` | `{"status": "ok", "version": "<version>"}` as JSON |

Any other path gets the 404 page. A known path with the wrong method gets 405.

## Data

The items live in a JSON file: the path in the `SHELF_DATA` environment variable, else
`shelf.json` in the current folder. A missing file is an empty shelf. The file holds the `items`
and the `next_id` to give, so the id of a deleted item is never given again. A file from 0.1.0 (a
bare list of items) is still read, and takes this form at its next change.

An item has an `id`, a `title` (1 to 200 characters), an optional `url` (starting with `http://`
or `https://`), a `status` (`to-read`, `reading` or `done`) and the date it was `added`.
