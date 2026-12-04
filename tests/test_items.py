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
