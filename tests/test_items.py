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


def _add(client, *titles):
    for title in titles:
        client.post("/items", {"title": title})


def test_the_item_page_has_the_delete_form(client):
    _add(client, "Dune")
    page = client.get("/items/1").text
    form = page.split('<form method="post" action="/items/1/delete">')[1].split("</form>")[0]
    assert ">Delete</button>" in form


def test_deleting_an_item_redirects_to_the_list(client):
    _add(client, "Dune")
    response = client.post("/items/1/delete", {})
    assert (response.status, response.headers["location"]) == (303, "/")


def test_a_deleted_item_is_gone_and_the_others_stay(client):
    _add(client, "Dune", "Emma", "Ulysses")
    client.post("/items/2/delete", {})
    listing = client.get("/").text
    assert "Emma" not in listing and "Dune" in listing and "Ulysses" in listing
    assert client.get("/items/2").status == 404
    assert client.get("/items/1").status == 200
    assert client.get("/items/3").status == 200


def test_deleting_an_unknown_item_gets_the_404_page(client):
    _add(client, "Dune")
    client.post("/items/1/delete", {})
    for path in ("/items/1/delete", "/items/99/delete"):
        response = client.post(path, {})
        assert response.status == 404
        assert "Not Found" in response.text


def test_the_delete_path_refuses_get(client):
    _add(client, "Dune")
    response = client.get("/items/1/delete")
    assert (response.status, response.headers["allow"]) == (405, "POST")
    assert client.get("/items/1").status == 200


def test_an_id_is_never_given_twice(client):
    _add(client, "Dune", "Emma")
    client.post("/items/2/delete", {})
    _add(client, "Ulysses")
    assert [i["id"] for i in store.load()] == [1, 3]
    client.post("/items/1/delete", {})
    client.post("/items/3/delete", {})
    _add(client, "Walden")
    assert [i["id"] for i in store.load()] == [4]


def _write_a_plain_list(path):
    """The data file as 0.1.0 wrote it."""
    items = [
        {"id": n, "title": title, "url": "", "status": "to-read", "added": "2026-12-01"}
        for n, title in ((1, "Dune"), (2, "Emma"))
    ]
    path.write_text(json.dumps(items), encoding="utf-8")


def test_a_plain_list_file_never_reuses_a_deleted_id(client, shelf_data):
    _write_a_plain_list(shelf_data)
    assert client.post("/items/2/delete", {}).status == 303
    _add(client, "Ulysses")
    assert [i["id"] for i in store.load()] == [1, 3]


def test_a_plain_list_file_keeps_its_items_through_a_status_change(client, shelf_data):
    _write_a_plain_list(shelf_data)
    client.post("/items/1/status", {"status": "done"})
    client.post("/items/2/delete", {})
    _add(client, "Ulysses")
    assert [(i["id"], i["status"]) for i in store.load()] == [(1, "done"), (3, "to-read")]
