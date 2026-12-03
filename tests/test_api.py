"""The read-only JSON API."""
from __future__ import annotations

import json
import re

import pytest

JSON = "application/json; charset=utf-8"


def seed(client, title="Dune", url=""):
    client.post("/items", {"title": title, "url": url})


def test_list_is_a_json_array_in_id_order(client):
    seed(client, "First", "https://example.com/1")
    seed(client, "Second")
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    items = json.loads(response.text)
    assert [i["id"] for i in items] == [1, 2]
    first = items[0]
    assert set(first) >= {"id", "title", "url", "status", "added"}
    assert isinstance(first["id"], int)
    assert first["title"] == "First"
    assert first["url"] == "https://example.com/1"
    assert first["status"] == "to-read"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", first["added"])


def test_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == []


def test_url_is_null_when_the_item_has_none(client):
    seed(client, "No link")
    assert json.loads(client.get("/api/items").text)[0]["url"] is None
    assert json.loads(client.get("/api/items/1").text)["url"] is None


def test_item_by_id(client):
    seed(client, "One")
    seed(client, "Two", "https://example.com/2")
    response = client.get("/api/items/2")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    item = json.loads(response.text)
    assert item["id"] == 2
    assert item["title"] == "Two"
    assert item["url"] == "https://example.com/2"
    assert set(item) >= {"id", "title", "url", "status", "added"}


@pytest.mark.parametrize("path", ["/api/items/99", "/api/items/abc", "/api/items/0"])
def test_unknown_id_is_a_json_404(client, path):
    seed(client)
    response = client.get(path)
    assert response.status == 404
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == {"error": "not found"}


@pytest.mark.parametrize("path", ["/api/items/", "/api/items/1/extra"])
def test_other_paths_under_api_items_stay_the_html_404(client, path):
    seed(client)
    response = client.get(path)
    assert response.status == 404
    assert response.headers["content-type"] == "text/html; charset=utf-8"


@pytest.mark.parametrize("path", ["/api/items", "/api/items/1"])
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_wrong_method_gets_405(client, path, method):
    seed(client)
    response = client._call(method, path)
    assert response.status == 405
    assert response.headers["allow"] == "GET"
    assert response.headers["content-type"] == "text/html; charset=utf-8"


def test_titles_are_given_as_entered(client):
    title = '<b>Café & "Co"</b>'
    seed(client, title)
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title
    assert "&amp;" not in client.get("/api/items").text
    assert "Café" in client.get("/api/items").text


def test_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
