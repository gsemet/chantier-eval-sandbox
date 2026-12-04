import datetime
import json

import pytest

from shelf import store

JSON_TYPE = "application/json; charset=utf-8"


def test_the_list_gives_every_item_with_its_fields(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/status", {"status": "reading"})
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON_TYPE
    first, second = json.loads(response.text)
    added = first.pop("added")
    assert datetime.date.fromisoformat(added).isoformat() == added == store.get(1)["added"]
    assert first == {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "to-read"}
    assert (second["id"], second["url"], second["status"]) == (2, None, "reading")


def test_the_list_of_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert json.loads(response.text) == []


def test_the_list_is_in_id_order(client):
    entry = {"title": "Dune", "url": "", "status": "to-read", "added": "2026-01-02"}
    store.save([{"id": i, **entry} for i in (3, 1, 2)])
    assert [i["id"] for i in json.loads(client.get("/api/items").text)] == [1, 2, 3]


def test_one_item_is_the_same_object_as_in_the_list(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma", "url": "https://example.com/emma"})
    response = client.get("/api/items/2")
    assert response.status == 200
    assert response.headers["content-type"] == JSON_TYPE
    assert json.loads(response.text) == json.loads(client.get("/api/items").text)[1]
    assert json.loads(client.get("/api/items/1").text)["url"] is None


def test_an_unknown_id_gets_a_json_404(client):
    response = client.get("/api/items/99")
    assert response.status == 404
    assert response.headers["content-type"] == JSON_TYPE
    assert json.loads(response.text) == {"error": "not found"}


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("path", ["/api/items", "/api/items/1", "/api/items/99"])
def test_any_other_method_gets_405(client, method, path):
    client.post("/items", {"title": "Dune"})
    before = store.load()
    response = client._call(method, path)
    assert response.status == 405
    assert response.headers["allow"] == "GET"
    assert store.load() == before


def test_titles_are_given_as_entered(client):
    title = "<b>Tom & \"Jerry's\"</b> été"
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items/1").text)["title"] == title
    assert json.loads(client.get("/api/items").text)[0]["title"] == title


def test_the_list_page_links_to_the_api(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
