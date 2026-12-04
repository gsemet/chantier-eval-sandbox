import json

import pytest

from shelf import store
from shelf.models import validate_item


def test_a_valid_item_is_trimmed():
    clean, error = validate_item("  A book  ", " https://example.com ")
    assert error is None
    assert clean == {"title": "A book", "url": "https://example.com"}


def test_the_link_is_optional():
    assert validate_item("A book", "")[1] is None


@pytest.mark.parametrize("title", ["", "   "])
def test_the_title_is_required(title):
    assert "required" in validate_item(title, "")[1]


def test_the_title_has_at_most_200_characters():
    assert validate_item("x" * 200, "")[1] is None
    assert "200" in validate_item("x" * 201, "")[1]


@pytest.mark.parametrize("url", ["example.com", "ftp://example.com", "javascript:alert(1)"])
def test_the_link_starts_with_http_or_https(url):
    assert "http" in validate_item("A book", url)[1]


def test_the_item_page_has_the_delete_form(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/items/1").text
    form = page.split('<form method="post" action="/items/1/delete">')[1].split("</form>")[0]
    assert '<button type="submit">Delete</button>' in form


def test_deleting_an_item_redirects_and_only_that_item_is_gone(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    response = client.post("/items/1/delete", {})
    assert (response.status, response.headers["location"]) == (303, "/")
    page = client.get("/").text
    assert "Dune" not in page and 'href="/items/1"' not in page
    assert "Emma" in page and 'href="/items/2"' in page
    assert client.get("/items/1").status == 404
    assert client.get("/items/2").status == 200


def test_deleting_an_unknown_item_gets_the_404_page(client):
    client.post("/items", {"title": "Dune"})
    response = client.post("/items/99/delete", {})
    assert response.status == 404
    assert "Not Found" in response.text
    assert [i["title"] for i in store.load()] == ["Dune"]


def test_get_on_the_delete_path_gets_405_and_deletes_nothing(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/items/1/delete")
    assert (response.status, response.headers["allow"]) == (405, "POST")
    assert client.get("/items/1").status == 200


@pytest.mark.parametrize("deleted, ids", [([2], [1, 3]), ([1], [2, 3]), ([2, 1], [3]), ([1, 2], [3])])
def test_an_id_is_never_given_twice(client, deleted, ids):
    client.post("/items", {"title": "First"})
    client.post("/items", {"title": "Second"})
    for item_id in deleted:
        client.post(f"/items/{item_id}/delete", {})
    client.post("/items", {"title": "Third"})
    assert [i["id"] for i in store.load()] == ids


def test_the_id_of_the_only_item_is_not_given_again(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items/1/delete", {})
    client.post("/items", {"title": "Emma"})
    assert client.get("/items/1").status == 404
    assert "Emma" in client.get("/items/2").text


def test_a_list_file_from_before_deletion_is_still_read(client, shelf_data):
    old = {"id": 4, "title": "Dune", "url": "", "status": "to-read", "added": "2026-01-01"}
    shelf_data.write_text(json.dumps([old]), encoding="utf-8")
    assert "Dune" in client.get("/items/4").text
    client.post("/items/4/delete", {})
    client.post("/items", {"title": "Emma"})
    assert [i["id"] for i in store.load()] == [5]


@pytest.fixture
def dune() -> dict:
    store.add("Dune", "https://example.com/dune")
    return store.set_status(1, "reading")


def test_the_edit_page_holds_the_current_values(client, dune):
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="Dune"' in response.text
    assert 'name="url" value="https://example.com/dune"' in response.text


def test_the_edit_page_escapes_the_current_values(client):
    store.add('"><script>', 'https://x.example/"><b>')
    page = client.get("/items/1/edit").text
    assert "<script>" not in page and "<b>" not in page
    assert 'value="&quot;&gt;&lt;script&gt;"' in page
    assert 'value="https://x.example/&quot;&gt;&lt;b&gt;"' in page


def test_the_edit_page_of_an_unknown_item_is_404(client):
    assert client.get("/items/99/edit").status == 404


def test_editing_saves_the_trimmed_values_and_keeps_the_rest(client, dune):
    # An old date, so that a save that stamps today's date again would show.
    dune["added"] = "2020-01-02"
    store.save([dune], 2)
    response = client.post("/items/1/edit", {"title": "  Emma ", "url": " http://example.com/emma "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    assert store.load() == [{**dune, "title": "Emma", "url": "http://example.com/emma"}]


def test_editing_can_remove_the_link(client, dune):
    assert client.post("/items/1/edit", {"title": "Dune", "url": ""}).status == 303
    assert store.get(1)["url"] == ""


@pytest.mark.parametrize(
    ("title", "url", "message"),
    [
        ("   ", "https://kept.example", "The title is required."),
        ("x" * 201, "", "The title is at most 200 characters."),
        ("Emma", "ftp://example.com", "The link must start with http:// or https://."),
    ],
)
def test_an_invalid_edit_gets_400_with_the_message_and_the_values(client, dune, title, url, message):
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert message in response.text
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert f'name="title" value="{title}"' in response.text
    assert f'name="url" value="{url}"' in response.text
    assert store.load() == [dune]


def test_an_invalid_edit_escapes_the_values_entered(client, dune):
    page = client.post("/items/1/edit", {"title": "<script>", "url": '"><i>'}).text
    assert "<script>" not in page and "<i>" not in page
    assert 'value="&lt;script&gt;"' in page and 'value="&quot;&gt;&lt;i&gt;"' in page


@pytest.mark.parametrize("title", ["Emma", ""])
def test_editing_an_unknown_item_is_404(client, dune, title):
    assert client.post("/items/99/edit", {"title": title, "url": ""}).status == 404
    assert store.load() == [dune]


def test_the_item_page_links_to_the_edit_page(client, dune):
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text


def test_the_edit_path_with_a_wrong_method_gets_405(client, dune):
    response = client._call("PUT", "/items/1/edit")
    assert (response.status, response.headers["allow"]) == (405, "GET, POST")
