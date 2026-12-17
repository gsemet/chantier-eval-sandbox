"""The JSON view of the items: /api/items and /api/items/<id>."""
from __future__ import annotations

import json

TYPE = "application/json; charset=utf-8"
FIELDS = {"id", "title", "url", "status", "added"}


def test_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == TYPE
    assert json.loads(response.text) == []


def test_the_list_is_an_array_in_id_order_with_the_fields(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/status", {"status": "done"})
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == TYPE
    items = json.loads(response.text)
    assert [i["id"] for i in items] == [1, 2]
    assert all(FIELDS <= set(i) for i in items)
    assert all(isinstance(i["id"], int) for i in items)
    assert items[0]["title"] == "Dune" and items[0]["status"] == "to-read"
    assert items[1]["title"] == "Emma" and items[1]["status"] == "done"
    for i in items:
        assert len(i["added"]) == 10 and i["added"][4] == "-" and i["added"][7] == "-"


def test_the_url_is_a_string_or_null(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    first, second = json.loads(client.get("/api/items").text)
    assert first["url"] == "https://example.com/dune"
    assert second["url"] is None


def test_one_item(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    response = client.get("/api/items/2")
    assert response.status == 200
    assert response.headers["content-type"] == TYPE
    item = json.loads(response.text)
    assert isinstance(item, dict) and FIELDS <= set(item)
    assert item["id"] == 2 and item["title"] == "Emma" and item["url"] is None
    assert json.loads(client.get("/api/items").text)[1] == item


def test_an_unknown_id_is_a_json_404(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/api/items/99")
    assert response.status == 404
    assert response.headers["content-type"] == TYPE
    assert json.loads(response.text) == {"error": "not found"}


def test_other_methods_get_405_on_both_paths(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/api/items", "/api/items/1", "/api/items/99"):
        assert client.post(path, {}).status == 405
        for method in ("PUT", "DELETE", "PATCH"):
            response = client._call(method, path)
            assert response.status == 405
            assert response.headers["allow"] == "GET"


def test_titles_are_not_html_escaped(client):
    title = '<b>Dune</b> & "co"'
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title
    assert "&lt;" not in client.get("/api/items").text


def test_the_list_page_links_to_the_json(client):
    for path in ("/", "/?status=done"):
        assert '<a href="/api/items">JSON</a>' in client.get(path).text
    assert '<a href="/api/items">JSON</a>' in client.post("/items", {"title": ""}).text


def test_other_api_paths_stay_404_pages(client):
    assert client.get("/api").status == 404
    assert client.get("/api/items/abc").status == 404
    assert client.get("/api/items/1/x").status == 404
