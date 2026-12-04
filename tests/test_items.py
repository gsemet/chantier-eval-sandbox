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


@pytest.fixture
def saved_item(client) -> dict:
    """An item with a status and a date added that an edit must keep."""
    entry = {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "reading", "added": "2020-01-02"}
    store.save([entry])
    return entry


def test_the_edit_page_holds_the_current_values(client, saved_item):
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="Dune"' in response.text
    assert 'name="url" value="https://example.com/dune"' in response.text


def test_the_edit_page_escapes_the_current_values(client):
    store.add('"><i>', 'https://x.example/"><b>')
    page = client.get("/items/1/edit").text
    assert "<i>" not in page and "<b>" not in page
    assert 'value="&quot;&gt;&lt;i&gt;"' in page
    assert 'value="https://x.example/&quot;&gt;&lt;b&gt;"' in page


def test_editing_saves_the_trimmed_values_and_keeps_the_rest(client, saved_item):
    response = client.post("/items/1/edit", {"title": "  Emma  ", "url": " https://example.com/emma "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    assert store.load() == [{**saved_item, "title": "Emma", "url": "https://example.com/emma"}]


def test_editing_changes_only_that_item(client, saved_item):
    other = store.add("Emma")
    client.post("/items/2/edit", {"title": "Persuasion", "url": ""})
    assert store.load() == [saved_item, {**other, "title": "Persuasion"}]


def test_editing_can_remove_the_link(client, saved_item):
    assert client.post("/items/1/edit", {"title": "Dune", "url": ""}).status == 303
    assert store.get(1)["url"] == ""


@pytest.mark.parametrize(
    ("title", "url", "message"),
    [
        ("   ", "https://kept.example", "The title is required."),
        ("x" * 201, "https://kept.example", "The title is at most 200 characters."),
        ("Kept title", "ftp://kept.example", "The link must start with http:// or https://."),
    ],
)
def test_an_invalid_edit_gets_400_with_the_message_and_the_values(client, saved_item, title, url, message):
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert message in response.text
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert f'name="title" value="{title.strip()}"' in response.text
    assert f'name="url" value="{url}"' in response.text
    assert store.load() == [saved_item]


def test_an_invalid_edit_escapes_the_values_entered(client, saved_item):
    page = client.post("/items/1/edit", {"title": "<i>", "url": '"><b>'}).text
    assert "<i>" not in page and "<b>" not in page
    assert 'value="&lt;i&gt;"' in page and 'value="&quot;&gt;&lt;b&gt;"' in page


def test_editing_an_unknown_item_gets_404(client, saved_item):
    assert client.get("/items/9/edit").status == 404
    assert client.post("/items/9/edit", {"title": "Emma"}).status == 404
    assert client.post("/items/9/edit", {"title": ""}).status == 404
    assert store.load() == [saved_item]


def test_the_item_page_links_to_the_edit_page(client, saved_item):
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_the_edit_path_refuses_other_methods(client, saved_item, method):
    response = client._call(method, "/items/1/edit")
    assert (response.status, response.headers["allow"]) == (405, "GET, POST")
