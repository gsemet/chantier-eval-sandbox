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


def _shelf_of_each_status(client):
    for item_id, (title, status) in enumerate((("Dune", "to-read"), ("Emma", "reading"), ("Ulysses", "done")), 1):
        client.post("/items", {"title": title})
        client.post(f"/items/{item_id}/status", {"status": status})


@pytest.mark.parametrize("status, title", [("to-read", "Dune"), ("reading", "Emma"), ("done", "Ulysses")])
def test_a_status_filter_shows_only_the_items_with_that_status(client, status, title):
    _shelf_of_each_status(client)
    response = client.get(f"/?status={status}")
    assert response.status == 200
    assert [t for t in ("Dune", "Emma", "Ulysses") if t in response.text] == [title]


@pytest.mark.parametrize("path", ["/", "/?status="])
def test_no_status_or_an_empty_one_shows_all_items(client, path):
    _shelf_of_each_status(client)
    response = client.get(path)
    assert response.status == 200
    assert all(t in response.text for t in ("Dune", "Emma", "Ulysses"))


def test_an_unknown_status_gets_400_with_the_value_escaped(client):
    response = client.get("/?status=lost")
    assert response.status == 400
    assert "Unknown status: lost" in response.text
    response = client.get("/?status=%3Ci%3E%22")
    assert response.status == 400
    assert "Unknown status: &lt;i&gt;&quot;" in response.text
    assert "<i>" not in response.text


FILTER_LINKS = [
    ("/", "All"),
    ("/?status=to-read", "To read"),
    ("/?status=reading", "Reading"),
    ("/?status=done", "Done"),
]


def _filter_nav(page):
    """The links of the filter nav, in order, as (href, label, is current)."""
    nav = page.split('<nav class="filters">')[1].split("</nav>")[0]
    links = re.findall(r'<a href="([^"]*)"( aria-current="page")?>([^<]*)</a>', nav)
    assert nav.count("aria-current") == sum(bool(current) for _, current, _ in links)
    return [(href, label, bool(current)) for href, current, label in links]


@pytest.mark.parametrize(
    "path, current",
    [("/", "/"), ("/?status=", "/")] + [(href, href) for href, _ in FILTER_LINKS[1:]],
)
def test_the_filter_nav_marks_only_the_current_filter(client, path, current):
    page = client.get(path).text
    assert _filter_nav(page) == [(href, label, href == current) for href, label in FILTER_LINKS]
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')


def test_the_list_after_an_invalid_item_is_unfiltered(client):
    _shelf_of_each_status(client)
    response = client.post("/items", {"title": ""})
    assert all(t in response.text for t in ("Dune", "Emma", "Ulysses"))
    assert [href for href, _, current in _filter_nav(response.text) if current] == ["/"]


@pytest.mark.parametrize("add_an_item", [False, True])
def test_a_filter_that_matches_nothing_says_so(client, add_an_item):
    if add_an_item:
        client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Nothing on the shelf yet." not in page
    assert "Dune" not in page


@pytest.mark.parametrize("path", ["/?status=done", "/?status=lost"])
def test_a_filtered_list_with_the_wrong_method_gets_405(client, path):
    assert client.post(path, {}).status == 405


def _stats_rows(page):
    table = page.split('<table class="stats">')[1].split("</table>")[0]
    return re.findall(r"<tr>\s*<th>(.*?)</th>\s*<td>(.*?)</td>\s*</tr>", table)


def test_the_statistics_page_of_an_empty_shelf_shows_four_zeros(client):
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert _stats_rows(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


def test_the_statistics_page_counts_the_items_by_status(client):
    for number in range(1, 7):
        client.post("/items", {"title": f"Book {number}"})
    for item_id, status in ((4, "reading"), (5, "done"), (6, "done")):
        client.post(f"/items/{item_id}/status", {"status": status})
    rows = _stats_rows(client.get("/stats").text)
    assert rows == [("To read", "3"), ("Reading", "1"), ("Done", "2"), ("Total", "6")]


def test_every_page_links_to_the_statistics(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/", "/items/1", "/stats", "/nope"):
        assert '<a href="/stats">Statistics</a>' in client.get(path).text


def test_the_statistics_page_refuses_post(client):
    response = client.post("/stats", {})
    assert (response.status, response.headers["allow"]) == (405, "GET")


def test_the_statistics_page_shows_the_version_in_its_footer(client):
    assert f"<footer>shelf {__version__}</footer>" in client.get("/stats").text


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}
