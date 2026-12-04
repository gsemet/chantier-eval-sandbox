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


def _titles(page: str) -> list[str]:
    return re.findall(r'<a href="/items/\d+">([^<]*)</a>', page)


def _filter_nav(page: str) -> str:
    return re.search(r'<nav class="filters">(.*?)</nav>', page, re.DOTALL).group(1)


@pytest.mark.parametrize(("status", "title"), [("to-read", "Dune"), ("reading", "Emma"), ("done", "Ulysses")])
def test_filtering_the_list_by_status(client, status, title):
    _one_item_per_status(client)
    response = client.get(f"/?status={status}")
    assert response.status == 200
    assert _titles(response.text) == [title]


@pytest.mark.parametrize("path", ["/", "/?status="])
def test_no_status_or_an_empty_one_lists_all_items(client, path):
    _one_item_per_status(client)
    response = client.get(path)
    assert response.status == 200
    assert _titles(response.text) == ["Dune", "Emma", "Ulysses"]


def test_an_unknown_status_gets_400_with_the_message(client):
    response = client.get("/?status=lost")
    assert response.status == 400
    assert "Unknown status: lost" in response.text


def test_the_unknown_status_is_escaped(client):
    response = client.get("/?status=%22%3E%3Cscript%3E")
    assert response.status == 400
    assert "Unknown status: &quot;&gt;&lt;script&gt;" in response.text
    assert "<script>" not in response.text


@pytest.mark.parametrize(
    ("path", "current"),
    [
        ("/", "All"),
        ("/?status=", "All"),
        ("/?status=to-read", "To read"),
        ("/?status=reading", "Reading"),
        ("/?status=done", "Done"),
    ],
)
def test_the_filter_links_mark_only_the_current_filter(client, path, current):
    page = client.get(path).text
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')
    links = re.findall(r'<a href="([^"]*)"( aria-current="page")?>([^<]*)</a>', _filter_nav(page))
    assert [(href, label) for href, _, label in links] == [
        ("/", "All"),
        ("/?status=to-read", "To read"),
        ("/?status=reading", "Reading"),
        ("/?status=done", "Done"),
    ]
    assert [label for _, mark, label in links if mark] == [current]
    assert _filter_nav(page).count("aria-current") == 1


@pytest.mark.parametrize("items", [[], ["Dune"]])
def test_a_filter_that_matches_nothing_says_so(client, items):
    for title in items:
        client.post("/items", {"title": title})
    response = client.get("/?status=done")
    assert response.status == 200
    assert "No items with this status." in response.text
    assert "Nothing on the shelf yet." not in response.text
    assert _titles(response.text) == []


def test_a_filtered_path_with_the_wrong_method_gets_405(client):
    response = client.post("/?status=done", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def _stats(page: str) -> list[tuple[str, str]]:
    table = re.search(r'<table class="stats">(.*?)</table>', page, re.DOTALL).group(1)
    return re.findall(r"<tr><th>([^<]*)</th><td>([^<]*)</td></tr>", table)


def test_the_statistics_page_counts_the_items_per_status(client):
    statuses = ("to-read", "to-read", "to-read", "reading", "reading", "done")
    for item_id, status in enumerate(statuses, 1):
        client.post("/items", {"title": f"Book {item_id}"})
        client.post(f"/items/{item_id}/status", {"status": status})
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert _stats(response.text) == [("To read", "3"), ("Reading", "2"), ("Done", "1"), ("Total", "6")]


def test_the_statistics_of_an_empty_shelf_are_four_zeros(client):
    response = client.get("/stats")
    assert response.status == 200
    assert _stats(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


@pytest.mark.parametrize("path", ["/", "/?status=done", "/?status=lost", "/items/1", "/stats", "/nope"])
def test_the_navigation_of_every_page_links_to_the_statistics(client, path):
    client.post("/items", {"title": "Dune"})
    header = re.search(r"<header>(.*?)</header>", client.get(path).text, re.DOTALL).group(1)
    assert '<a href="/stats">Statistics</a>' in header


def test_posting_to_the_statistics_page_gets_405(client):
    response = client.post("/stats", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def test_the_statistics_page_shows_the_version_in_its_footer(client):
    response = client.get("/stats")
    assert response.status == 200
    assert f"<footer>shelf {__version__}</footer>" in response.text


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}
