"""The JSON API: GET /api/items and GET /api/items/<id>."""
from __future__ import annotations

import datetime
import json

from shelf import store

JSON_TYPE = "application/json; charset=utf-8"
NOT_FOUND = {"error": "not found"}


def test_the_list_is_json_with_status_200(client):
    store.add("One")
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON_TYPE
    assert isinstance(json.loads(response.text), list)


def test_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert json.loads(response.text) == []


def test_the_list_is_in_id_order(client):
    for title in ("First", "Second", "Third"):
        store.add(title)
    items = json.loads(client.get("/api/items").text)
    assert [i["id"] for i in items] == [1, 2, 3]
    assert [i["title"] for i in items] == ["First", "Second", "Third"]


def test_the_list_is_sorted_even_if_the_file_is_not(client):
    store.add("First")
    store.add("Second")
    document = {"next_id": 3, "items": list(reversed(store.load()))}
    store.data_path().write_text(json.dumps(document), encoding="utf-8")
    items = json.loads(client.get("/api/items").text)
    assert [i["id"] for i in items] == [1, 2]


def test_url_is_null_without_a_link_and_a_string_with_one(client):
    store.add("No link")
    store.add("Linked", "https://example.com/a")
    items = json.loads(client.get("/api/items").text)
    assert items[0]["url"] is None
    assert items[1]["url"] == "https://example.com/a"


def test_the_fields_and_their_types(client):
    store.add("Typed", "https://example.com")
    (item,) = json.loads(client.get("/api/items").text)
    assert set(item) >= {"id", "title", "url", "status", "added"}
    assert isinstance(item["id"], int) and not isinstance(item["id"], bool)
    assert isinstance(item["title"], str)
    assert isinstance(item["status"], str)
    assert datetime.date.fromisoformat(item["added"]).isoformat() == item["added"]
    assert len(item["added"]) == 10


def test_one_item(client):
    store.add("First")
    store.add("Second", "https://example.com/b")
    response = client.get("/api/items/2")
    assert response.status == 200
    assert response.headers["content-type"] == JSON_TYPE
    item = json.loads(response.text)
    assert item["id"] == 2
    assert item["title"] == "Second"
    assert item["url"] == "https://example.com/b"
    assert item["status"] == "to-read"


def test_one_item_without_a_link_has_a_null_url(client):
    store.add("No link")
    assert json.loads(client.get("/api/items/1").text)["url"] is None


def test_an_unknown_id_is_a_json_404(client):
    store.add("One")
    response = client.get("/api/items/99")
    assert response.status == 404
    assert response.headers["content-type"] == JSON_TYPE
    assert json.loads(response.text) == NOT_FOUND


def test_a_non_numeric_id_is_a_json_404(client):
    for segment in ("abc", "1x", "-1", "1.5", "%20"):
        response = client.get(f"/api/items/{segment}")
        assert response.status == 404, segment
        assert response.headers["content-type"] == JSON_TYPE, segment
        assert json.loads(response.text) == NOT_FOUND, segment


def test_a_non_ascii_digit_id_is_a_json_404(client):
    store.add("One")
    store.add("Two")
    store.add("Three")
    response = client.get("/api/items/٣")  # ARABIC-INDIC DIGIT THREE
    assert response.status == 404
    assert response.headers["content-type"] == JSON_TYPE
    assert json.loads(response.text) == NOT_FOUND


def test_a_huge_digit_id_is_a_json_404(client):
    store.add("One")
    for digits in ("9" * 4300, "9" * 5000):
        response = client.get(f"/api/items/{digits}")
        assert response.status == 404, len(digits)
        assert response.headers["content-type"] == JSON_TYPE, len(digits)
        assert json.loads(response.text) == NOT_FOUND, len(digits)


def test_other_methods_get_405_on_the_list(client):
    for method in ("POST", "PUT", "DELETE", "PATCH", "HEAD"):
        response = client._call(method, "/api/items")
        assert response.status == 405, method
        assert response.headers["allow"] == "GET", method


def test_other_methods_get_405_on_an_item(client):
    store.add("One")
    for method in ("POST", "PUT", "DELETE", "PATCH", "HEAD"):
        response = client._call(method, "/api/items/1")
        assert response.status == 405, method
        assert response.headers["allow"] == "GET", method
    assert len(store.load()) == 1


def test_a_post_does_not_change_the_shelf(client):
    response = client.post("/api/items", {"title": "Sneaky"})
    assert response.status == 405
    assert store.load() == []


def test_titles_are_given_as_entered_not_escaped(client):
    title = '<script>alert(1)</script> & "q"'
    client.post("/items", {"title": title})
    (item,) = json.loads(client.get("/api/items").text)
    assert item["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title
    assert "&lt;" not in client.get("/api/items").text


def test_non_ascii_titles_round_trip(client):
    store.add("Les Misérables")
    assert json.loads(client.get("/api/items").text)[0]["title"] == "Les Misérables"


def test_the_index_links_to_the_json(client):
    page = client.get("/")
    assert '<a href="/api/items">JSON</a>' in page.text
    store.add("One")
    assert '<a href="/api/items">JSON</a>' in client.get("/").text


def test_the_html_pages_still_escape(client):
    client.post("/items", {"title": "<script>alert(1)</script>"})
    for path in ("/", "/items/1"):
        text = client.get(path).text
        assert "<script>" not in text, path
        assert "&lt;script&gt;" in text, path


def test_the_html_404_is_unchanged_elsewhere(client):
    response = client.get("/api/nothing")
    assert response.status == 404
    assert response.headers["content-type"] == "text/html; charset=utf-8"
