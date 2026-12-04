import pytest

from shelf import store
from shelf.models import validate_new


def test_the_item_page_has_a_delete_form(client):
    item = store.add("A book")
    page = client.get(f"/items/{item['id']}").text
    form = page.split(f'<form method="post" action="/items/{item["id"]}/delete">')[1].split("</form>")[0]
    assert '<button type="submit">Delete</button>' in form


def test_deleting_an_item_redirects_to_the_list_and_keeps_the_others(client):
    gone = store.add("Gone book")
    kept = store.add("Kept book")
    response = client.post(f"/items/{gone['id']}/delete", {})
    assert response.status == 303
    assert response.headers["location"] == "/"
    listing = client.get("/").text
    assert "Gone book" not in listing and f'href="/items/{gone["id"]}"' not in listing
    assert "Kept book" in listing
    assert client.get(f"/items/{gone['id']}").status == 404
    assert client.get(f"/items/{kept['id']}").status == 200


def test_deleting_an_unknown_item_is_the_404_page(client):
    kept = store.add("Kept book")
    response = client.post("/items/99/delete", {})
    assert response.status == 404
    assert "404 Not Found" in response.text
    assert store.load() == [kept]


def test_get_on_the_delete_path_is_405_and_deletes_nothing(client):
    item = store.add("A book")
    response = client.get(f"/items/{item['id']}/delete")
    assert response.status == 405
    assert response.headers["allow"] == "POST"
    assert store.load() == [item]


@pytest.mark.parametrize("deleted", [[1], [3], [3, 2, 1]], ids=["lowest", "highest", "all"])
def test_an_id_is_never_given_twice(client, deleted):
    for title in ("One", "Two", "Three"):
        client.post("/items", {"title": title})
    for item_id in deleted:
        assert client.post(f"/items/{item_id}/delete", {}).status == 303
    client.post("/items", {"title": "Four"})
    assert store.load()[-1]["id"] == 4


def test_an_edit_keeps_the_deleted_ids_used(client):
    for title in ("One", "Two"):
        client.post("/items", {"title": title})
    assert client.post("/items/2/edit", {"title": "Deux", "url": ""}).status == 303
    assert client.post("/items/2/delete", {}).status == 303
    assert client.post("/items/1/edit", {"title": "Un", "url": ""}).status == 303
    client.post("/items", {"title": "Three"})
    assert [(i["id"], i["title"]) for i in store.load()] == [(1, "Un"), (3, "Three")]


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
