import json

import pytest

from shelf import store

JSON = "application/json; charset=utf-8"
FIRST = {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "reading", "added": "2026-12-30"}
SECOND = {"id": 2, "title": "Emma", "url": "", "status": "to-read", "added": "2026-12-31"}


def test_the_list_holds_all_items_in_id_order(client):
    store.save([SECOND, FIRST], next_id=3)
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == [FIRST, {**SECOND, "url": None}]


def test_the_list_of_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert json.loads(response.text) == []


def test_one_item(client):
    store.save([FIRST, SECOND], next_id=3)
    response = client.get("/api/items/1")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == FIRST


def test_an_item_without_a_link_has_a_null_url(client):
    client.post("/items", {"title": "Emma"})
    assert json.loads(client.get("/api/items/1").text)["url"] is None


def test_an_unknown_item_gets_a_json_404(client):
    response = client.get("/api/items/99")
    assert response.status == 404
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == {"error": "not found"}


def test_a_deleted_item_is_gone_from_the_api(client):
    store.save([FIRST, SECOND], next_id=3)
    client.post("/items/1/delete", {})
    assert [i["id"] for i in json.loads(client.get("/api/items").text)] == [2]
    response = client.get("/api/items/1")
    assert response.status == 404
    assert json.loads(response.text) == {"error": "not found"}


def test_titles_are_given_as_entered(client):
    title = '<b>"Tom" & Jerry\'s café</b>'
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("path", ["/api/items", "/api/items/1", "/api/items/99"])
def test_other_methods_get_405(client, method, path):
    store.save([FIRST], next_id=2)
    response = client._call(method, path)
    assert response.status == 405
    assert response.headers["allow"] == "GET"
    assert store.load() == [FIRST]


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
