import datetime
import json

import pytest

from shelf import store

JSON = "application/json; charset=utf-8"


def _get(client, path: str, status: int = 200):
    response = client.get(path)
    assert response.status == status
    assert response.headers["content-type"] == JSON
    return json.loads(response.text)


def test_an_empty_shelf_is_an_empty_array(client):
    assert _get(client, "/api/items") == []


def test_all_items_with_their_fields(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/status", {"status": "reading"})
    today = datetime.date.fromisoformat(store.get(1)["added"]).isoformat()
    assert _get(client, "/api/items") == [
        {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "to-read", "added": today},
        {"id": 2, "title": "Emma", "url": None, "status": "reading", "added": today},
    ]


def test_the_items_are_in_id_order(client):
    store.save(
        [
            {"id": i, "title": f"Book {i}", "url": "", "status": "to-read", "added": "2026-01-02"}
            for i in (3, 1, 2)
        ],
        next_id=4,
    )
    assert [entry["id"] for entry in _get(client, "/api/items")] == [1, 2, 3]


def test_one_item(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma", "url": "https://example.com/emma"})
    assert _get(client, "/api/items/2") == {
        "id": 2,
        "title": "Emma",
        "url": "https://example.com/emma",
        "status": "to-read",
        "added": store.get(2)["added"],
    }


def test_an_unknown_item_gets_404_as_json(client):
    assert _get(client, "/api/items/99", 404) == {"error": "not found"}


def test_titles_are_not_html_escaped(client):
    title = "<b>Tom & \"Jerry's\"</b> é"
    client.post("/items", {"title": title})
    assert _get(client, "/api/items/1")["title"] == title
    assert _get(client, "/api/items")[0]["title"] == title
    assert "&amp;" not in client.get("/api/items").text


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
@pytest.mark.parametrize("path", ["/api/items", "/api/items/1", "/api/items/99"])
def test_any_other_method_gets_405(client, method, path):
    client.post("/items", {"title": "Dune"})
    response = client._call(method, path)
    assert (response.status, response.headers["allow"]) == (405, "GET")
    assert len(store.load()) == 1


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
