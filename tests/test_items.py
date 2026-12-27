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
    store.save([{**OLD, "title": 'A "<b>" book', "url": "https://example.com/?a=1&b=2"}])
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="A &quot;&lt;b&gt;&quot; book"' in response.text
    assert 'name="url" value="https://example.com/?a=1&amp;b=2"' in response.text


def test_an_edit_saves_the_trimmed_title_and_link_only(client):
    store.save([OLD])
    response = client.post("/items/1/edit", {"title": "  Another  ", "url": " http://example.org "})
    assert response.status == 303
    assert response.headers["location"] == "/items/1"
    assert store.load() == [{**OLD, "title": "Another", "url": "http://example.org"}]


def test_an_edit_can_remove_the_link(client):
    store.save([OLD])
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
    store.save([OLD])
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
    store.save([OLD])
    response = client._call("DELETE", "/items/1/edit")
    assert response.status == 405
    assert response.headers["allow"] == "GET, POST"


def test_the_item_page_links_to_the_edit_page(client):
    store.save([OLD])
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text
