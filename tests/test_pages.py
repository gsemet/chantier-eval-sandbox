import json
import re
from urllib.parse import urlencode

import pytest

from shelf import __version__, store
from shelf.models import STATUSES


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


def add_one_item_per_status(client):
    for number, status in enumerate(STATUSES, start=1):
        client.post("/items", {"title": f"Book {status}"})
        client.post(f"/items/{number}/status", {"status": status})


def filter_links(page):
    nav = re.search(r'<nav class="filters">(.*?)</nav>', page, re.DOTALL).group(1)
    return re.findall(r'<a href="([^"]*)"([^>]*)>([^<]*)</a>', nav)


@pytest.mark.parametrize("status", STATUSES)
def test_a_status_filter_lists_only_the_items_with_that_status(client, status):
    add_one_item_per_status(client)
    response = client.get(f"/?status={status}")
    assert response.status == 200
    assert [s for s in STATUSES if f"Book {s}" in response.text] == [status]


@pytest.mark.parametrize("path", ["/", "/?status="])
def test_no_status_or_an_empty_one_lists_all_items(client, path):
    add_one_item_per_status(client)
    response = client.get(path)
    assert response.status == 200
    assert all(f"Book {s}" in response.text for s in STATUSES)


@pytest.mark.parametrize("value", ["lost", "Done", "done "])
def test_an_unknown_status_filter_gets_400_with_the_message(client, value):
    response = client.get("/?" + urlencode({"status": value}))
    assert response.status == 400
    assert f"Unknown status: {value}" in response.text


def test_an_unknown_status_filter_is_escaped(client):
    response = client.get("/?" + urlencode({"status": '"><script>alert(1)</script>'}))
    assert response.status == 400
    assert "<script>" not in response.text
    assert "Unknown status: &quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;" in response.text


@pytest.mark.parametrize(
    ("path", "current"),
    [("/", "All"), ("/?status=", "All"), ("/?status=to-read", "To read"),
     ("/?status=reading", "Reading"), ("/?status=done", "Done")],
)
def test_the_filter_links_mark_the_current_filter_only(client, path, current):
    links = filter_links(client.get(path).text)
    assert [(href, label) for href, _, label in links] == [
        ("/", "All"),
        ("/?status=to-read", "To read"),
        ("/?status=reading", "Reading"),
        ("/?status=done", "Done"),
    ]
    assert {label: attributes for _, attributes, label in links if attributes} == {current: ' aria-current="page"'}


def test_the_filter_links_are_above_the_list(client):
    page = client.get("/").text
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')


@pytest.mark.parametrize("add_item", [False, True])
def test_a_filter_that_matches_nothing_says_so(client, add_item):
    if add_item:
        client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Nothing on the shelf yet." not in page and "Dune" not in page


def test_a_filtered_list_escapes_user_text(client):
    client.post("/items", {"title": "<script>alert(1)</script>"})
    page = client.get("/?status=to-read").text
    assert "<script>" not in page and "&lt;script&gt;" in page


def test_a_filtered_list_still_refuses_a_post(client):
    assert client.post("/?status=done", {}).status == 405
    assert client.post("/?status=lost", {}).status == 405


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def _stats_rows(page):
    table = page.split('<table class="stats">')[1].split("</table>")[0]
    return re.findall(r"<tr><th>([^<]*)</th><td>([^<]*)</td></tr>", table)


def test_the_statistics_page_of_an_empty_shelf_shows_four_zeros(client):
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert _stats_rows(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


def test_the_statistics_page_counts_the_items_by_status(client):
    for number in range(6):
        client.post("/items", {"title": f"Book {number}"})
    client.post("/items/1/status", {"status": "reading"})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})
    rows = _stats_rows(client.get("/stats").text)
    assert rows == [("To read", "3"), ("Reading", "2"), ("Done", "1"), ("Total", "6")]


def test_every_page_links_to_the_statistics(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/", "/items/1", "/items/1/edit", "/stats", "/nope"):
        assert '<a href="/stats">Statistics</a>' in client.get(path).text, path


def test_the_statistics_page_only_answers_get(client):
    response = client.post("/stats", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def test_the_statistics_page_shows_the_version_in_its_footer(client):
    response = client.get("/stats")
    assert response.status == 200
    assert f"<footer>shelf {__version__}</footer>" in response.text


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}
