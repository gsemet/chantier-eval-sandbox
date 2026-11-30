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


def test_the_item_page_has_a_delete_form(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/items/1")
    assert response.status == 200
    assert '<form method="post" action="/items/1/delete">' in response.text
    assert "<button type=\"submit\">Delete</button>" in response.text


def test_deleting_an_item_redirects_and_leaves_other_items(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Foundation"})

    response = client.post("/items/1/delete", {})
    assert (response.status, response.headers["location"]) == (303, "/")

    index = client.get("/").text
    assert "Dune" not in index and 'href="/items/1"' not in index
    assert "Foundation" in index and 'href="/items/2"' in index

    gone = client.get("/items/1")
    assert gone.status == 404 and "Not Found" in gone.text
    assert client.get("/items/2").status == 200


def test_deleting_an_unknown_or_already_deleted_item_gets_404(client):
    missing = client.post("/items/99/delete", {})
    assert missing.status == 404 and "Not Found" in missing.text

    client.post("/items", {"title": "Dune"})
    assert client.post("/items/1/delete", {}).status == 303

    again = client.post("/items/1/delete", {})
    assert again.status == 404 and "Not Found" in again.text


def test_get_on_delete_path_gets_405(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/items/1/delete", "/items/99/delete"):
        response = client.get(path)
        assert response.status == 405
        assert response.headers["allow"] == "POST"


def test_ids_are_never_reused_after_delete_and_status_update(client):
    client.post("/items", {"title": "First"})
    client.post("/items", {"title": "Second"})
    assert client.post("/items/2/delete", {}).status == 303
    assert client.post("/items/1/status", {"status": "done"}).status == 303

    assert client.post("/items", {"title": "Third"}).status == 303
    index = client.get("/").text
    assert 'href="/items/3"' in index and 'href="/items/2"' not in index

    assert client.post("/items/1/delete", {}).status == 303
    assert client.post("/items/3/delete", {}).status == 303
    assert "Nothing on the shelf yet." in client.get("/").text

    assert client.post("/items", {"title": "Fourth"}).status == 303
    assert 'href="/items/4"' in client.get("/").text
