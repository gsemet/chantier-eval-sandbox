import json
from html import escape

import pytest

from shelf import store
from shelf.models import validate_new

OLD = {"id": 1, "title": "A book", "url": "https://example.com", "status": "reading", "added": "2020-01-02"}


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


def test_the_edit_page_holds_the_current_values_escaped(client):
    store.save([{**OLD, "title": 'A "<b>" book', "url": "https://example.com/?a=1&b=2"}], 2)
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="A &quot;&lt;b&gt;&quot; book"' in response.text
    assert 'name="url" value="https://example.com/?a=1&amp;b=2"' in response.text


def test_an_edit_saves_the_trimmed_title_and_link_only(client):
    store.save([OLD], 2)
    response = client.post("/items/1/edit", {"title": "  Another  ", "url": " http://example.org "})
    assert response.status == 303
    assert response.headers["location"] == "/items/1"
    assert store.load() == [{**OLD, "title": "Another", "url": "http://example.org"}]


def test_an_edit_can_remove_the_link(client):
    store.save([OLD], 2)
    assert client.post("/items/1/edit", {"title": "A book", "url": ""}).status == 303
    assert store.get(1)["url"] == ""


@pytest.mark.parametrize(
    "title, url, message",
    [
        ("   ", "", "The title is required."),
        ("x" * 201, "", "The title is at most 200 characters."),
        ("A <i>", '"><i>', "The link must start with http:// or https://."),
    ],
)
def test_an_invalid_edit_shows_the_form_again_and_saves_nothing(client, title, url, message):
    store.save([OLD], 2)
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert message in response.text
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert f'name="title" value="{escape(title.strip())}"' in response.text
    assert f'name="url" value="{escape(url)}"' in response.text
    assert store.load() == [OLD]


def test_editing_an_unknown_item_gets_404(client):
    assert client.get("/items/9/edit").status == 404
    assert client.post("/items/9/edit", {"title": "A book", "url": ""}).status == 404
    assert store.load() == []


def test_the_edit_page_refuses_other_methods(client):
    store.save([OLD], 2)
    response = client._call("DELETE", "/items/1/edit")
    assert response.status == 405
    assert response.headers["allow"] == "GET, POST"


def test_the_item_page_links_to_the_edit_page(client):
    store.save([OLD], 2)
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text


def _add(client, *titles):
    for title in titles:
        client.post("/items", {"title": title})


def test_the_item_page_has_a_delete_button(client):
    _add(client, "A book")
    page = client.get("/items/1").text
    form = page.split('<form method="post" action="/items/1/delete">')[1].split("</form>")[0]
    assert '<button type="submit">Delete</button>' in form


def test_delete_removes_the_item_and_redirects_to_the_list(client):
    _add(client, "Gone", "Stays")
    response = client.post("/items/1/delete", {})
    assert response.status == 303
    assert response.headers["location"] == "/"
    listing = client.get("/").text
    assert "Gone" not in listing and "/items/1" not in listing
    assert '<a href="/items/2">Stays</a>' in listing
    assert client.get("/items/1").status == 404
    assert client.get("/items/2").status == 200


@pytest.mark.parametrize("path", ["/items/99/delete", "/items/1/delete"])
def test_deleting_an_unknown_item_is_the_404_page(client, path):
    _add(client, "Gone")
    client.post("/items/1/delete", {})
    response = client.post(path, {})
    assert response.status == 404
    assert "Not Found" in response.text


def test_get_on_the_delete_path_is_405_and_deletes_nothing(client):
    _add(client, "Stays")
    response = client.get("/items/1/delete")
    assert response.status == 405
    assert response.headers["allow"] == "POST"
    assert client.get("/items/1").status == 200


@pytest.mark.parametrize("deleted", [[2], [2, 1]], ids=["the_highest", "every_item"])
def test_an_id_is_never_given_twice(client, deleted):
    _add(client, "First", "Second")
    for item_id in deleted:
        client.post(f"/items/{item_id}/delete", {})
    client.post("/items/1/status", {"status": "done"})
    client.post("/items/1/edit", {"title": "First again", "url": ""})
    _add(client, "Third")
    assert '<a href="/items/3">Third</a>' in client.get("/").text
    assert client.get("/items/2").status == 404


def test_data_saved_as_a_plain_list_keeps_its_items_and_ids(client, shelf_data):
    old = [{"id": i, "title": f"Old {i}", "url": "", "status": "to-read", "added": "2026-01-01"} for i in (1, 2)]
    shelf_data.write_text(json.dumps(old), encoding="utf-8")
    assert "Old 1" in client.get("/").text
    assert client.post("/items/2/delete", {}).status == 303
    _add(client, "New")
    listing = client.get("/").text
    assert "Old 1" in listing
    assert '<a href="/items/3">New</a>' in listing
