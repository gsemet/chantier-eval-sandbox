import datetime
import json

import pytest

from shelf import store

JSON_TYPE = "application/json; charset=utf-8"


def _two_items(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    store.set_status(2, "reading")


def _expected():
    first, second = (i["added"] for i in store.load())
    return [
        {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "to-read", "added": first},
        {"id": 2, "title": "Emma", "url": None, "status": "reading", "added": second},
    ]


def test_the_list_of_items(client):
    _two_items(client)
    response = client.get("/api/items")
    assert (response.status, response.headers["content-type"]) == (200, JSON_TYPE)
    assert json.loads(response.text) == _expected()


def test_the_date_added_is_year_month_day(client):
    before = datetime.date.today()
    client.post("/items", {"title": "Dune"})
    after = datetime.date.today()
    added = json.loads(client.get("/api/items/1").text)["added"]
    assert added in {before.isoformat(), after.isoformat()}


def test_the_list_is_in_id_order_whatever_the_order_in_the_file(client):
    _two_items(client)
    store.save(list(reversed(store.load())), 3)
    assert [i["id"] for i in json.loads(client.get("/api/items").text)] == [1, 2]


def test_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert (response.status, json.loads(response.text)) == (200, [])


@pytest.mark.parametrize("item_id", [1, 2])
def test_one_item(client, item_id):
    _two_items(client)
    response = client.get(f"/api/items/{item_id}")
    assert (response.status, response.headers["content-type"]) == (200, JSON_TYPE)
    assert json.loads(response.text) == _expected()[item_id - 1]


@pytest.mark.parametrize("item_id", ["99", "0", "-1", "1.5", "abc", "1\n", "²", "9" * 5000])
def test_an_unknown_id_gets_404_in_json(client, item_id):
    _two_items(client)
    response = client.get(f"/api/items/{item_id}")
    assert (response.status, response.headers["content-type"]) == (404, JSON_TYPE)
    assert json.loads(response.text) == {"error": "not found"}


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("path", ["/api/items", "/api/items/1", "/api/items/99"])
def test_other_methods_get_405_and_change_nothing(client, method, path):
    _two_items(client)
    before = store.load()
    response = client._call(method, path, b"title=Ulysses&status=done")
    assert (response.status, response.headers["allow"]) == (405, "GET")
    assert store.load() == before


def test_titles_are_given_as_entered(client):
    title = "<script>\"Tom\" & 'Jerry'</script> éè 日本"
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
