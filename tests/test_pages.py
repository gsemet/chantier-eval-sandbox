import json
import re

import pytest

from shelf import __version__, store


def test_the_index_shows_an_empty_shelf_and_the_form(client):
    response = client.get("/")
    assert response.status == 200
    assert "Nothing on the shelf yet." in response.text
    assert '<form method="post" action="/items">' in response.text
    assert __version__ in response.text  # the footer


def test_adding_an_item_redirects_and_the_list_shows_it(client):
    response = client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    assert (response.status, response.headers["location"]) == (303, "/")
    page = client.get("/").text
    assert 'href="/items/1"' in page and "Dune" in page and "to-read" in page


def test_an_invalid_item_gets_400_with_the_message_and_the_values(client):
    response = client.post("/items", {"title": "", "url": "https://kept.example"})
    assert response.status == 400
    assert "The title is required." in response.text
    assert 'value="https://kept.example"' in response.text
    assert store.load() == []


def test_a_bad_link_gets_400(client):
    assert client.post("/items", {"title": "Dune", "url": "nope"}).status == 400


def test_the_item_page(client):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    response = client.get("/items/1")
    assert response.status == 200
    assert "Dune" in response.text and 'href="https://example.com/dune"' in response.text


def test_an_unknown_item_gets_the_404_page(client):
    response = client.get("/items/99")
    assert response.status == 404
    assert "Not Found" in response.text


def test_setting_the_status(client):
    client.post("/items", {"title": "Dune"})
    response = client.post("/items/1/status", {"status": "reading"})
    assert (response.status, response.headers["location"]) == (303, "/items/1")
    assert store.get(1)["status"] == "reading"


def test_a_status_must_be_known_and_the_item_must_exist(client):
    client.post("/items", {"title": "Dune"})
    assert client.post("/items/1/status", {"status": "lost"}).status == 400
    assert client.post("/items/9/status", {"status": "done"}).status == 404
    assert store.get(1)["status"] == "to-read"


def test_user_text_is_escaped(client):
    client.post("/items", {"title": "<script>alert(1)</script>", "url": 'https://x.example/"><b>'})
    for page in (client.get("/").text, client.get("/items/1").text):
        assert "<script>" not in page and "<b>" not in page
        assert "&lt;script&gt;" in page


def test_the_error_message_and_values_are_escaped(client):
    page = client.post("/items", {"title": "", "url": '"><i>'}).text
    assert "<i>" not in page


def test_unknown_paths_get_404_and_wrong_methods_get_405(client):
    assert client.get("/nope").status == 404
    assert client.get("/items").status == 405
    assert client.post("/", {}).status == 405
    assert client.get("/items/1/status").status == 405
    assert client.post("/healthz", {}).status == 405


def test_a_query_string_is_not_part_of_the_path(client):
    assert client.get("/?status=done").status == 200


def _one_item_per_status(client):
    for item_id, (title, status) in enumerate((("Dune", "to-read"), ("Emma", "reading"), ("Ulysses", "done")), 1):
        client.post("/items", {"title": title})
        client.post(f"/items/{item_id}/status", {"status": status})


@pytest.mark.parametrize(("status", "title"), [("to-read", "Dune"), ("reading", "Emma"), ("done", "Ulysses")])
def test_the_list_filtered_by_status(client, status, title):
    _one_item_per_status(client)
    response = client.get(f"/?status={status}")
    assert response.status == 200
    assert [t for t in ("Dune", "Emma", "Ulysses") if t in response.text] == [title]


@pytest.mark.parametrize("path", ["/", "/?status="])
def test_no_status_or_an_empty_one_lists_all_items(client, path):
    _one_item_per_status(client)
    response = client.get(path)
    assert response.status == 200
    assert all(t in response.text for t in ("Dune", "Emma", "Ulysses"))


def test_an_unknown_status_gets_400_with_the_value_escaped(client):
    response = client.get("/?status=%3Cb%3E")
    assert response.status == 400
    assert "Unknown status: &lt;b&gt;" in response.text
    assert "<b>" not in response.text


@pytest.mark.parametrize(
    ("path", "current"),
    [("/", "All"), ("/?status=to-read", "To read"), ("/?status=reading", "Reading"), ("/?status=done", "Done")],
)
def test_the_filter_links_mark_the_current_one(client, path, current):
    page = client.get(path).text
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')
    nav = page.split('<nav class="filters">')[1].split("</nav>")[0]
    links = (("/", "All"), ("/?status=to-read", "To read"), ("/?status=reading", "Reading"), ("/?status=done", "Done"))
    mark = ' aria-current="page"'
    expected = [f'<a href="{href}"{mark if label == current else ""}>{label}</a>' for href, label in links]
    assert [line.strip() for line in nav.strip().splitlines()] == expected


def test_a_filter_that_matches_nothing_says_so(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Nothing on the shelf yet." not in page and "Dune" not in page


def test_a_wrong_method_on_the_filtered_list_gets_405(client):
    assert client.post("/?status=done", {}).status == 405
    assert client.post("/?status=lost", {}).status == 405


def _stats_rows(page):
    table = page.split('<table class="stats">')[1].split("</table>")[0]
    return re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", table)


def test_the_statistics_page_counts_the_items_by_status(client):
    for item_id, status in enumerate(("to-read", "to-read", "to-read", "reading", "reading", "done"), 1):
        client.post("/items", {"title": f"Book {item_id}"})
        client.post(f"/items/{item_id}/status", {"status": status})
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert _stats_rows(response.text) == [("To read", "3"), ("Reading", "2"), ("Done", "1"), ("Total", "6")]


def test_the_statistics_of_an_empty_shelf_are_four_zeros(client):
    page = client.get("/stats").text
    assert _stats_rows(page) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


@pytest.mark.parametrize("path", ["/", "/items/1", "/stats", "/nope", "/?status=lost"])
def test_every_page_links_to_the_statistics(client, path):
    client.post("/items", {"title": "Dune"})
    assert '<a href="/stats">Statistics</a>' in client.get(path).text


def test_the_statistics_page_shows_the_version_in_its_footer(client):
    response = client.get("/stats")
    assert response.status == 200
    assert f"<footer>shelf {__version__}</footer>" in response.text


def test_a_post_to_the_statistics_gets_405(client):
    response = client.post("/stats", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}
