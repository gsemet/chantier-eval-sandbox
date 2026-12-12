import pytest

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
    client.post("/items", {"title": title, "url": ""})


def test_the_item_page_has_a_delete_form(client):
    _add(client, "Dune")
    page = client.get("/items/1").text
    assert '<form method="post" action="/items/1/delete">' in page
    assert ">Delete</button>" in page


def test_deleting_redirects_to_the_list(client):
    _add(client, "Dune")
    response = client.post("/items/1/delete", {})
    assert (response.status, response.headers["location"]) == (303, "/")


def test_a_deleted_item_is_gone_and_the_others_stay(client):
    _add(client, "Dune")
    _add(client, "Emma")
    client.post("/items/1/delete", {})
    assert "Dune" not in client.get("/").text
    assert "Emma" in client.get("/").text
    assert client.get("/items/1").status == 404
    assert client.get("/items/2").status == 200


def test_deleting_an_unknown_item_gets_the_404_page(client):
    response = client.post("/items/99/delete", {})
    assert response.status == 404
    assert "Not Found" in response.text


def test_get_on_the_delete_path_gets_405(client):
    _add(client, "Dune")
    response = client.get("/items/1/delete")
    assert (response.status, response.headers["allow"]) == (405, "POST")
    assert client.get("/items/1").status == 200


def test_a_deleted_id_is_not_given_again(client):
    _add(client, "Dune")
    _add(client, "Emma")
    client.post("/items/2/delete", {})
    _add(client, "Kim")
    assert client.get("/items/2").status == 404
    assert client.get("/items/3").status == 200
