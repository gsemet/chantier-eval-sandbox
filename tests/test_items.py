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


def test_an_edit_keeps_the_next_id(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items/2/delete", {})
    assert client.post("/items/1/edit", {"title": "Ubik", "url": ""}).status == 303
    client.post("/items", {"title": "Ulysses"})
    assert client.get("/items/3").status == 200
    assert client.get("/items/2").status == 404


def _an_old_item_being_read() -> dict:
    entry = {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "reading", "added": "2020-01-02"}
    store.save([entry], 2)
    return entry


def test_the_edit_page_holds_the_current_values(client):
    _an_old_item_being_read()
    response = client.get("/items/1/edit")
    assert response.status == 200
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert 'name="title" value="Dune"' in response.text
    assert 'name="url" value="https://example.com/dune"' in response.text
    assert "<script" not in response.text


def test_the_edit_page_escapes_the_current_values(client):
    store.add('"><script>alert(1)</script>', 'https://x.example/"><b>')
    page = client.get("/items/1/edit").text
    assert "<script>" not in page and "<b>" not in page
    assert 'value="&quot;&gt;&lt;script&gt;' in page
    assert 'value="https://x.example/&quot;&gt;&lt;b&gt;"' in page


def test_editing_saves_the_trimmed_values_and_keeps_the_status_and_date(client):
    entry = _an_old_item_being_read()
    response = client.post("/items/1/edit", {"title": "  Emma  ", "url": " http://example.com/emma "})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    assert store.load() == [{**entry, "title": "Emma", "url": "http://example.com/emma"}]


def test_editing_can_remove_the_link(client):
    _an_old_item_being_read()
    assert client.post("/items/1/edit", {"title": "x" * 200, "url": ""}).status == 303
    assert (store.get(1)["title"], store.get(1)["url"]) == ("x" * 200, "")


@pytest.mark.parametrize(
    "title, url, message",
    [
        ("   ", "https://kept.example", "The title is required."),
        ("x" * 201, "https://kept.example", "The title is at most 200 characters."),
        ("Kept", "ftp://kept.example", "The link must start with http:// or https://."),
    ],
)
def test_an_invalid_edit_gets_400_with_the_message_and_the_values(client, title, url, message):
    entry = _an_old_item_being_read()
    response = client.post("/items/1/edit", {"title": title, "url": url})
    assert response.status == 400
    assert message in response.text
    assert '<form method="post" action="/items/1/edit">' in response.text
    assert f'name="title" value="{title}"' in response.text
    assert f'name="url" value="{url}"' in response.text
    assert store.load() == [entry]


def test_an_invalid_edit_escapes_the_values_entered(client):
    _an_old_item_being_read()
    page = client.post("/items/1/edit", {"title": '"><i>', "url": '"><b>'}).text
    assert "<i>" not in page and "<b>" not in page
    assert 'value="&quot;&gt;&lt;i&gt;"' in page and 'value="&quot;&gt;&lt;b&gt;"' in page


def test_editing_an_unknown_item_gets_404(client):
    entry = _an_old_item_being_read()
    assert client.get("/items/9/edit").status == 404
    assert client.post("/items/9/edit", {"title": "Emma", "url": ""}).status == 404
    assert client.post("/items/9/edit", {"title": "", "url": ""}).status == 404
    assert store.load() == [entry]


def test_the_edit_path_with_a_wrong_method_gets_405(client):
    _an_old_item_being_read()
    response = client._call("PUT", "/items/1/edit")
    assert (response.status, response.headers["allow"]) == (405, "GET, POST")


def test_the_item_page_links_to_the_edit_page(client):
    _an_old_item_being_read()
    assert '<a href="/items/1/edit">Edit</a>' in client.get("/items/1").text
