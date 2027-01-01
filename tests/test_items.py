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


# Editing. The stored item has a status and a date that adding would not give it.
STORED = {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "done", "added": "2020-05-17"}


@pytest.fixture
def stored() -> dict:
    store.save([STORED])
    return STORED


def test_the_edit_page_holds_the_current_values(client, stored):
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="Dune"' in response.text
    assert 'name="url" value="https://example.com/dune"' in response.text


def test_the_edit_page_escapes_the_current_values(client):
    store.save([{**STORED, "title": '"><script>', "url": 'https://x.example/"><b>'}])
    page = client.get("/items/1/edit").text
    assert "<script>" not in page and "<b>" not in page
    assert 'value="&quot;&gt;&lt;script&gt;"' in page
    assert 'value="https://x.example/&quot;&gt;&lt;b&gt;"' in page


def test_a_valid_edit_is_trimmed_saved_and_redirects(client, stored):
    response = client.post("/items/1/edit", {"title": "  Emma  ", "url": " http://example.com/emma "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    assert store.load() == [{**stored, "title": "Emma", "url": "http://example.com/emma"}]


def test_editing_can_remove_the_link(client, stored):
    assert client.post("/items/1/edit", {"title": "Dune", "url": ""}).status == 303
    assert store.get(1)["url"] == ""


def test_editing_changes_only_the_edited_item(client, stored):
    other = {**STORED, "id": 2, "title": "Emma"}
    store.save([stored, other])
    client.post("/items/2/edit", {"title": "Ulysses", "url": ""})
    assert store.load() == [stored, {**other, "title": "Ulysses", "url": ""}]


@pytest.mark.parametrize(
    "title, url",
    [("   ", ""), ("x" * 201, ""), ("Emma", "example.com"), ("Emma", "javascript:alert(1)")],
)
def test_an_invalid_edit_is_refused_like_an_invalid_add(client, stored, title, url):
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert validate_new(title, url)[1] in response.text
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert f'name="title" value="{title}"' in response.text
    assert f'name="url" value="{url}"' in response.text
    assert store.load() == [stored]


def test_an_invalid_edit_escapes_the_values_entered(client, stored):
    response = client.post("/items/1/edit", {"title": "<i>", "url": '"><b>'})
    assert response.status == 400
    assert "<i>" not in response.text and "<b>" not in response.text
    assert 'value="&lt;i&gt;"' in response.text and 'value="&quot;&gt;&lt;b&gt;"' in response.text


def test_editing_an_unknown_item_gets_404(client, stored):
    assert client.get("/items/9/edit").status == 404
    assert client.post("/items/9/edit", {"title": "Emma", "url": ""}).status == 404
    assert client.post("/items/9/edit", {"title": "", "url": ""}).status == 404
    assert store.load() == [stored]


def test_the_item_page_links_to_the_edit_page(client, stored):
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text


def test_the_edit_page_refuses_other_methods_with_405(client, stored):
    response = client._call("DELETE", "/items/1/edit")
    assert (response.status, response.headers["allow"]) == (405, "GET, POST")
