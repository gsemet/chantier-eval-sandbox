import json

import pytest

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
    assert client.post("/items", {"title": title}).status == 303


def test_the_item_page_has_a_delete_form(client):
    _add(client, "A book")
    page = client.get("/items/1").text
    assert '<form method="post" action="/items/1/delete">' in page
    assert "Delete</button>" in page
    assert "<script" not in page


def test_deleting_answers_303_to_the_list(client):
    _add(client, "A book")
    response = client.post("/items/1/delete", {})
    assert response.status == 303
    assert response.headers["location"] == "/"


def test_deleting_an_unknown_item_gives_the_404_page(client):
    _add(client, "A book")
    response = client.post("/items/99/delete", {})
    assert response.status == 404
    assert response.text == client.get("/nowhere").text
    assert "A book" in client.get("/").text


def test_get_on_the_delete_path_is_405_even_for_an_unknown_item(client):
    _add(client, "A book")
    for path in ("/items/1/delete", "/items/99/delete"):
        response = client.get(path)
        assert response.status == 405
        assert response.headers["allow"] == "POST"
    assert client.get("/items/1").status == 200


def test_a_deleted_item_is_gone_and_the_others_stay(client):
    for title in ("First book", "Second book", "Third book"):
        _add(client, title)
    client.post("/items/2/delete", {})
    listing = client.get("/").text
    assert "Second book" not in listing
    assert "First book" in listing and "Third book" in listing
    assert client.get("/items/2").status == 404
    assert client.get("/items/1").status == 200
    assert client.get("/items/3").status == 200


def test_an_id_is_not_given_again_after_deleting_the_last_item(client):
    _add(client, "One")
    _add(client, "Two")
    client.post("/items/2/delete", {})
    _add(client, "Three")
    assert client.get("/items/2").status == 404
    assert "Three" in client.get("/items/3").text


def test_an_id_is_not_given_again_after_deleting_a_middle_item(client):
    for title in ("One", "Two", "Three"):
        _add(client, title)
    client.post("/items/2/delete", {})
    _add(client, "Four")
    assert client.get("/items/2").status == 404
    assert "Four" in client.get("/items/4").text


def test_a_legacy_bare_list_file_still_loads_and_keeps_the_rule(client, shelf_data):
    legacy = [
        {"id": 1, "title": "Old one", "url": "", "status": "to-read", "added": "2026-01-01"},
        {"id": 5, "title": "Old five", "url": "", "status": "done", "added": "2026-01-02"},
    ]
    shelf_data.write_text(json.dumps(legacy), encoding="utf-8")
    assert "Old five" in client.get("/").text
    client.post("/items/5/delete", {})
    _add(client, "New")
    assert client.get("/items/5").status == 404
    assert "New" in client.get("/items/6").text
    assert json.loads(shelf_data.read_text(encoding="utf-8"))["next_id"] == 7
