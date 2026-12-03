import json

import pytest

from shelf import store
from shelf.models import validate_new


def test_a_valid_item_is_trimmed():
    clean, error = validate_new("  A book  ", " https://example.com ")
    assert error is None
    assert clean == {"title": "A book", "url": "https://example.com"}


def test_the_link_is_optional():
    assert validate_new("A book", "")[1] is None


@pytest.mark.parametrize("title", ["", "   "])
def test_the_title_is_required(title):
    assert "required" in validate_new(title, "")[1]


def test_the_title_has_at_most_200_characters():
    assert validate_new("x" * 200, "")[1] is None
    assert "200" in validate_new("x" * 201, "")[1]


@pytest.mark.parametrize("url", ["example.com", "ftp://example.com", "javascript:alert(1)"])
def test_the_link_starts_with_http_or_https(url):
    assert "http" in validate_new("A book", url)[1]


def _add(client, title):
    assert client.post("/items", {"title": title, "url": ""}).status == 303


def test_the_item_page_has_a_delete_form_and_button(client):
    _add(client, "A book")
    page = client.get("/items/1").text
    assert '<form method="post" action="/items/1/delete">' in page
    assert ">Delete</button>" in page


def test_deleting_an_item_redirects_to_the_list(client):
    _add(client, "A book")
    response = client.post("/items/1/delete", {})
    assert response.status == 303
    assert response.headers["location"] == "/"


def test_deleting_an_unknown_item_is_the_404_page(client):
    response = client.post("/items/99/delete", {})
    assert response.status == 404
    assert "404" in response.text


def test_get_on_the_delete_path_is_405_even_for_an_unknown_id(client):
    _add(client, "A book")
    for item_id in (1, 99):
        response = client.get(f"/items/{item_id}/delete")
        assert response.status == 405
        assert response.headers["allow"] == "POST"
    assert client.get("/items/1").status == 200


def test_a_deleted_item_is_gone_and_the_others_stay(client):
    for title in ("First book", "Second book", "Third book"):
        _add(client, title)
    client.post("/items/2/delete", {})
    index = client.get("/").text
    assert "Second book" not in index
    assert "First book" in index and "Third book" in index
    assert client.get("/items/2").status == 404
    assert client.get("/items/1").status == 200
    assert client.get("/items/3").status == 200


def test_an_id_is_not_reused_after_deleting_the_highest_id(client):
    _add(client, "One")
    _add(client, "Two")
    client.post("/items/2/delete", {})
    _add(client, "Three")
    assert [i["id"] for i in store.load()] == [1, 3]
    assert client.get("/items/2").status == 404


def test_an_id_is_not_reused_after_deleting_a_middle_id(client):
    for title in ("One", "Two", "Three"):
        _add(client, title)
    client.post("/items/2/delete", {})
    _add(client, "Four")
    assert [i["id"] for i in store.load()] == [1, 3, 4]


def test_the_next_id_survives_a_reload_and_a_status_change(client, shelf_data):
    _add(client, "One")
    _add(client, "Two")
    client.post("/items/2/delete", {})
    client.post("/items/1/status", {"status": "done"})
    assert json.loads(shelf_data.read_text(encoding="utf-8"))["next_id"] == 3
    _add(client, "Three")
    assert [i["id"] for i in store.load()] == [1, 3]


def test_deleting_every_item_keeps_the_next_id(client):
    _add(client, "One")
    client.post("/items/1/delete", {})
    assert store.load() == []
    assert "Nothing on the shelf yet." in client.get("/").text
    _add(client, "Two")
    assert [i["id"] for i in store.load()] == [2]


def test_an_old_bare_list_file_still_loads(client, shelf_data):
    old = [
        {"id": 1, "title": "Old one", "url": "", "status": "to-read", "added": "2026-01-01"},
        {"id": 4, "title": "Old four", "url": "", "status": "done", "added": "2026-01-02"},
    ]
    shelf_data.write_text(json.dumps(old), encoding="utf-8")
    assert "Old four" in client.get("/").text
    client.post("/items/4/delete", {})
    _add(client, "New")
    assert [i["id"] for i in store.load()] == [1, 5]


def test_an_empty_data_file_is_an_empty_shelf(client, shelf_data):
    shelf_data.write_text("", encoding="utf-8")
    assert store.load() == []
    _add(client, "First")
    assert [i["id"] for i in store.load()] == [1]
