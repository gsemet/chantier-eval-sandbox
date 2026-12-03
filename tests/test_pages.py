import json
import re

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


def _one_item_per_status(client):
    for number, (title, status) in enumerate(zip(("Emma", "Dune", "Ulysses"), STATUSES), start=1):
        client.post("/items", {"title": title})
        store.set_status(number, status)


@pytest.mark.parametrize(
    "path, shown",
    [
        ("/?status=to-read", {"Emma"}),
        ("/?status=reading", {"Dune"}),
        ("/?status=done", {"Ulysses"}),
        ("/", {"Emma", "Dune", "Ulysses"}),
        ("/?status=", {"Emma", "Dune", "Ulysses"}),
    ],
)
def test_the_list_is_filtered_by_status(client, path, shown):
    _one_item_per_status(client)
    response = client.get(path)
    assert response.status == 200
    assert {t for t in ("Emma", "Dune", "Ulysses") if t in response.text} == shown


def test_an_unknown_status_gets_400_with_the_value_escaped_once(client):
    response = client.get("/?status=%3Ci%3E%26")
    assert response.status == 400
    assert "<p>Unknown status: &lt;i&gt;&amp;</p>" in response.text
    assert "<i>" not in response.text and "&amp;lt;" not in response.text


@pytest.mark.parametrize(
    "path, current",
    [
        ("/", "/"),
        ("/?status=", "/"),
        ("/?status=to-read", "/?status=to-read"),
        ("/?status=reading", "/?status=reading"),
        ("/?status=done", "/?status=done"),
    ],
)
def test_the_filter_links_above_the_list_mark_the_current_one(client, path, current):
    page = client.get(path).text
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')
    nav = page.split('<nav class="filters">')[1].split("</nav>")[0]
    links = re.findall(r'<a href="([^"]*)"([^>]*)>([^<]*)</a>', nav)
    assert [(href, label) for href, _, label in links] == [
        ("/", "All"),
        ("/?status=to-read", "To read"),
        ("/?status=reading", "Reading"),
        ("/?status=done", "Done"),
    ]
    assert {href: attributes for href, attributes, _ in links if attributes} == {current: ' aria-current="page"'}


@pytest.mark.parametrize("titles", [[], ["Dune"]])
def test_a_filter_that_matches_nothing_says_so(client, titles):
    for title in titles:
        client.post("/items", {"title": title})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Nothing on the shelf yet." not in page


def test_an_empty_shelf_with_no_filter_keeps_its_message(client):
    page = client.get("/").text
    assert "Nothing on the shelf yet." in page and "No items with this status." not in page


def test_the_filtered_list_still_refuses_other_methods(client):
    response = client.post("/?status=done", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def _stats_rows(page):
    table = page.split('<table class="stats">')[1].split("</table>")[0]
    return re.findall(r"<tr>\s*<th>([^<]*)</th>\s*<td>([^<]*)</td>\s*</tr>", table)


def test_the_statistics_page_counts_the_items_in_four_rows(client):
    for number, status in enumerate(("to-read", "reading", "reading", "done", "done", "done"), start=1):
        client.post("/items", {"title": f"Book {number}"})
        store.set_status(number, status)
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert _stats_rows(response.text) == [("To read", "1"), ("Reading", "2"), ("Done", "3"), ("Total", "6")]


def test_the_statistics_of_an_empty_shelf_are_four_zeros(client):
    response = client.get("/stats")
    assert response.status == 200
    assert _stats_rows(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


@pytest.mark.parametrize("path", ["/", "/?status=done", "/?status=lost", "/items/1", "/stats", "/nope"])
def test_the_navigation_of_every_page_links_to_the_statistics(client, path):
    client.post("/items", {"title": "Dune"})
    header = client.get(path).text.split("<header>")[1].split("</header>")[0]
    nav = header.split("<nav>")[1].split("</nav>")[0]
    assert '<a href="/stats">Statistics</a>' in nav


def test_the_statistics_page_refuses_other_methods(client):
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
