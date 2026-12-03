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


def test_the_item_page_has_the_delete_form(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/items/1").text
    form = page.split('<form method="post" action="/items/1/delete">')[1].split("</form>")[0]
    assert ">Delete</button>" in form


def test_deleting_an_item_redirects_and_removes_only_that_item(client):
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
    response = client.post("/items/9/delete", {})
    assert response.status == 404
    assert "Not Found" in response.text
    assert "Dune" in client.get("/").text


def test_get_on_the_delete_path_gets_405_and_keeps_the_item(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/items/1/delete")
    assert (response.status, response.headers["allow"]) == (405, "POST")
    assert client.get("/items/1").status == 200


@pytest.mark.parametrize("deleted", [[2], [1, 2]], ids=["the last item", "every item"])
def test_an_id_is_never_given_twice(client, deleted):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    for item_id in deleted:
        client.post(f"/items/{item_id}/delete", {})
    for item_id in {1, 2} - set(deleted):  # a later write keeps the next id
        client.post(f"/items/{item_id}/status", {"status": "done"})
    client.post("/items", {"title": "Ulysses"})
    assert client.get("/items/3").status == 200
    assert client.get("/items/2").status == 404
