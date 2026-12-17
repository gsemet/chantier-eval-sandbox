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


def test_the_item_page_has_a_delete_form_and_button(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/items/1").text
    assert '<form method="post" action="/items/1/delete">' in page
    assert ">Delete</button>" in page
    assert "<script" not in page


def test_deleting_redirects_to_the_list(client):
    client.post("/items", {"title": "Dune"})
    response = client.post("/items/1/delete", {})
    assert (response.status, response.headers["location"]) == (303, "/")


def test_deleting_an_unknown_item_gets_the_404_page(client):
    client.post("/items", {"title": "Dune"})
    response = client.post("/items/9/delete", {})
    assert response.status == 404
    assert "Not Found" in response.text
    assert store.get(1) is not None


def test_get_on_the_delete_path_gets_405(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/items/1/delete")
    assert response.status == 405
    assert response.headers["allow"] == "POST"
    assert store.get(1) is not None


def test_a_deleted_item_is_gone_and_the_others_stay(client):
    for title in ("Dune", "Emma", "Ulysses"):
        client.post("/items", {"title": title})
    client.post("/items/2/delete", {})
    page = client.get("/").text
    assert "Emma" not in page and 'href="/items/2"' not in page
    assert "Dune" in page and "Ulysses" in page
    assert client.get("/items/2").status == 404
    assert client.get("/items/1").status == 200
    assert client.get("/items/3").status == 200


def test_an_id_is_not_given_again_after_deleting_the_highest(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/delete", {})
    client.post("/items", {"title": "Ulysses"})
    assert client.get("/items/2").status == 404
    assert "Ulysses" in client.get("/items/3").text


def test_an_id_is_not_given_again_after_deleting_every_item(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/1/delete", {})
    client.post("/items/2/delete", {})
    assert store.load() == []
    client.post("/items", {"title": "Ulysses"})
    assert [i["id"] for i in store.load()] == [3]


def test_the_next_id_is_kept_in_the_file(client, shelf_data):
    client.post("/items", {"title": "Dune"})
    client.post("/items/1/delete", {})
    data = json.loads(shelf_data.read_text(encoding="utf-8"))
    assert data == {"next_id": 2, "items": []}
    assert [p.name for p in shelf_data.parent.iterdir()] == ["shelf.json"]


def test_a_legacy_file_that_is_a_bare_list_still_loads(client, shelf_data):
    legacy = [
        {"id": 4, "title": "Old", "url": "", "status": "done", "added": "2026-01-01"},
        {"id": 7, "title": "Older", "url": "", "status": "to-read", "added": "2026-01-02"},
    ]
    shelf_data.write_text(json.dumps(legacy), encoding="utf-8")
    page = client.get("/").text
    assert "Old" in page and "Older" in page
    client.post("/items/7/delete", {})
    client.post("/items", {"title": "New"})
    assert [i["id"] for i in store.load()] == [4, 8]


def _shelf_with_one_item(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items/1/status", {"status": "reading"})


def test_the_edit_page_holds_the_current_values_escaped(client):
    client.post("/items", {"title": 'A "<b>" book', "url": "https://x.example/?a=1&b=2"})
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="A &quot;&lt;b&gt;&quot; book"' in response.text
    assert 'name="url" value="https://x.example/?a=1&amp;b=2"' in response.text
    assert "<b>" not in response.text


def test_the_edit_page_of_an_unknown_item_is_a_404(client):
    assert client.get("/items/9/edit").status == 404


def test_editing_saves_trimmed_values_and_keeps_status_and_date(client):
    _shelf_with_one_item(client)
    before = store.get(1)
    response = client.post("/items/1/edit", {"title": "  Dune Messiah  ", "url": " https://example.com/m "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    after = store.get(1)
    assert (after["title"], after["url"]) == ("Dune Messiah", "https://example.com/m")
    assert (after["status"], after["added"], after["id"]) == ("reading", before["added"], 1)


def test_editing_can_clear_the_link(client):
    _shelf_with_one_item(client)
    assert client.post("/items/1/edit", {"title": "Dune", "url": ""}).status == 303
    assert store.get(1)["url"] == ""


@pytest.mark.parametrize(
    ("title", "url", "message"),
    [("  ", "", "required"), ("x" * 201, "", "200"), ("Dune", "ftp://example.com", "http")],
)
def test_an_invalid_edit_is_a_400_with_the_error_and_the_values_entered(client, title, url, message):
    _shelf_with_one_item(client)
    before = store.get(1)
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert "<p class=\"error\">" in response.text and message in response.text
    assert f'name="title" value="{title.strip()}"' in response.text
    assert f'name="url" value="{url.strip()}"' in response.text
    assert store.get(1) == before


def test_an_invalid_edit_escapes_the_values_entered(client):
    _shelf_with_one_item(client)
    page = client.post("/items/1/edit", {"title": "", "url": '"><i>'}).text
    assert "<i>" not in page and "&quot;&gt;&lt;i&gt;" in page


def test_editing_an_unknown_item_is_a_404(client):
    assert client.post("/items/9/edit", {"title": "Dune", "url": ""}).status == 404
    assert store.load() == []


def test_the_edit_route_refuses_other_methods(client):
    client.post("/items", {"title": "Dune"})
    for method in ("PUT", "DELETE"):
        assert client._call(method, "/items/1/edit").status == 405


def test_the_item_page_links_to_the_edit_page(client):
    client.post("/items", {"title": "Dune"})
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text
