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


def test_the_edit_page_shows_the_current_values_escaped(client):
    client.post("/items", {"title": 'A "q" <b>', "url": "https://example.com/a"})
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="A &quot;q&quot; &lt;b&gt;"' in response.text
    assert 'name="url" value="https://example.com/a"' in response.text
    assert "<b>" not in response.text


def test_editing_saves_trimmed_values_and_keeps_status_and_date(client):
    client.post("/items", {"title": "Dune", "url": ""})
    client.post("/items/1/status", {"status": "done"})
    before = store.get(1)
    response = client.post("/items/1/edit", {"title": "  Dune 2  ", "url": " https://example.com/d "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    after = store.get(1)
    assert (after["title"], after["url"]) == ("Dune 2", "https://example.com/d")
    assert (after["status"], after["added"]) == (before["status"], before["added"])


def test_an_invalid_edit_gets_400_with_the_message_and_values_and_saves_nothing(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/d"})
    for data, message in (
        ({"title": "  ", "url": "https://kept.example"}, "The title is required."),
        ({"title": "x" * 201, "url": ""}, "at most 200"),
        ({"title": "New", "url": "ftp://kept.example"}, "must start with http"),
    ):
        response = client.post("/items/1/edit", data)
        assert response.status == 400
        assert message in response.text
        assert f'value="{data["url"]}"' in response.text
    assert store.get(1)["title"] == "Dune"
    assert store.get(1)["url"] == "https://example.com/d"


def test_the_edit_error_page_escapes_the_values(client):
    client.post("/items", {"title": "Dune"})
    page = client.post("/items/1/edit", {"title": "", "url": '"><i>'}).text
    assert "<i>" not in page


def test_editing_an_unknown_item_gets_404(client):
    assert client.get("/items/9/edit").status == 404
    assert client.post("/items/9/edit", {"title": "x", "url": ""}).status == 404


def test_the_edit_route_rejects_other_methods(client):
    client.post("/items", {"title": "Dune"})
    assert client._call("PUT", "/items/1/edit").status == 405
    assert client._call("DELETE", "/items/1/edit").status == 405


def test_the_item_page_links_to_the_edit_page(client):
    client.post("/items", {"title": "Dune"})
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text
