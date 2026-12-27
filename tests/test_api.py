import json

import pytest

from shelf import store

JSON = "application/json; charset=utf-8"


def test_the_list_is_empty_on_an_empty_shelf(client):
    response = client.get("/api/items")
    assert (response.status, response.headers["content-type"]) == (200, JSON)
    assert json.loads(response.text) == []


def test_the_list_gives_every_item_in_id_order(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/status", {"status": "reading"})
    first, second = store.load()
    store.save([second, first], 3)  # the order in the file is not the order of the answer
    response = client.get("/api/items")
    assert (response.status, response.headers["content-type"]) == (200, JSON)
    assert json.loads(response.text) == [
        {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "to-read", "added": first["added"]},
        {"id": 2, "title": "Emma", "url": None, "status": "reading", "added": second["added"]},
    ]


def test_one_item(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/api/items/1")
    assert (response.status, response.headers["content-type"]) == (200, JSON)
    assert json.loads(response.text) == {
        "id": 1,
        "title": "Dune",
        "url": None,
        "status": "to-read",
        "added": store.get(1)["added"],
    }


def test_an_unknown_item_gets_404_as_json(client):
    response = client.get("/api/items/99")
    assert (response.status, response.headers["content-type"]) == (404, JSON)
    assert json.loads(response.text) == {"error": "not found"}


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "HEAD"])
@pytest.mark.parametrize("path", ["/api/items", "/api/items/1"])
def test_other_methods_get_405(client, method, path):
    store.add("Dune")
    response = client._call(method, path)
    assert (response.status, response.headers["allow"]) == (405, "GET")
    assert [i["title"] for i in store.load()] == ["Dune"]


def test_titles_are_given_as_entered(client):
    title = """<b>"Tom & Jerry's"</b> — été"""
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
