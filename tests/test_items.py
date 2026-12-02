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


# Editing an item: GET and POST /items/<id>/edit.


def _seed(title="A book", url="https://example.com"):
    return store.add(title, url)["id"]


def test_the_edit_page_has_a_form_with_the_current_values(client):
    item_id = _seed("A book", "https://example.com/a")
    response = client.get(f"/items/{item_id}/edit")
    assert response.status == 200
    assert f'<form method="post" action="/items/{item_id}/edit">' in response.text
    assert 'name="title" value="A book"' in response.text
    assert 'name="url" value="https://example.com/a"' in response.text
    assert "<script" not in response.text


def test_the_edit_page_escapes_the_current_values(client):
    item_id = _seed('A "quoted" <b>book</b> & co', "https://example.com/?a=1&b=\"2\"")
    text = client.get(f"/items/{item_id}/edit").text
    assert "<b>" not in text
    assert 'value="A &quot;quoted&quot; &lt;b&gt;book&lt;/b&gt; &amp; co"' in text
    assert 'value="https://example.com/?a=1&amp;b=&quot;2&quot;"' in text


def test_the_edit_page_of_an_unknown_item_is_404(client):
    assert client.get("/items/99/edit").status == 404


def test_a_valid_edit_saves_trimmed_values_and_redirects(client):
    item_id = _seed("Old", "https://old.example")
    store.set_status(item_id, "reading")
    before = store.get(item_id)
    response = client.post(f"/items/{item_id}/edit", {"title": "  New title  ", "url": " https://new.example "})
    assert response.status == 303
    assert response.headers["location"] == f"/items/{item_id}"
    after = store.get(item_id)
    assert after["title"] == "New title"
    assert after["url"] == "https://new.example"
    assert after["status"] == "reading"
    assert after["added"] == before["added"]
    assert after["id"] == item_id


def test_an_edit_can_clear_the_link(client):
    item_id = _seed("A book", "https://example.com")
    response = client.post(f"/items/{item_id}/edit", {"title": "A book", "url": ""})
    assert response.status == 303
    assert store.get(item_id)["url"] == ""


@pytest.mark.parametrize(
    ("title", "url", "message"),
    [
        ("   ", "https://x.example", "The title is required."),
        ("x" * 201, "https://x.example", "at most 200"),
        ("New", "ftp://x.example", "must start with http://"),
    ],
)
def test_an_invalid_edit_is_400_with_the_message_and_the_values(client, title, url, message):
    item_id = _seed("Old", "https://old.example")
    response = client.post(f"/items/{item_id}/edit", {"title": title, "url": url})
    assert response.status == 400
    assert message in response.text
    assert f'action="/items/{item_id}/edit"' in response.text
    assert f'name="url" value="{url}"' in response.text
    assert f'name="title" value="{title.strip()}"' in response.text
    assert store.get(item_id)["title"] == "Old"
    assert store.get(item_id)["url"] == "https://old.example"


def test_an_invalid_edit_escapes_the_values_entered(client):
    item_id = _seed()
    response = client.post(f"/items/{item_id}/edit", {"title": "", "url": 'javascript:"<i>"&'})
    assert response.status == 400
    assert 'value="javascript:&quot;&lt;i&gt;&quot;&amp;"' in response.text
    assert "<i>" not in response.text


def test_editing_an_unknown_item_is_404_even_with_an_invalid_body(client):
    assert client.post("/items/99/edit", {"title": "New", "url": ""}).status == 404
    assert client.post("/items/99/edit", {"title": "", "url": "nope"}).status == 404
    assert store.load() == []


def test_the_item_page_links_to_the_edit_page(client):
    item_id = _seed()
    text = client.get(f"/items/{item_id}").text
    assert f'<a href="/items/{item_id}/edit">Edit</a>' in text


@pytest.mark.parametrize("method", ["PUT", "DELETE", "PATCH"])
def test_the_edit_path_with_the_wrong_method_is_405(client, method):
    item_id = _seed()
    response = client._call(method, f"/items/{item_id}/edit")
    assert response.status == 405
    assert response.headers["allow"] == "GET, POST"
