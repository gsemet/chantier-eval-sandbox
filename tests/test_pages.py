import json
import re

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


def _three_items(client):
    for title in ("Dune", "Emma", "Ulysses"):
        client.post("/items", {"title": title})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})


def test_filtering_by_each_status_lists_only_those_items(client):
    _three_items(client)
    for status, shown, hidden in (
        ("to-read", "Dune", ("Emma", "Ulysses")),
        ("reading", "Emma", ("Dune", "Ulysses")),
        ("done", "Ulysses", ("Dune", "Emma")),
    ):
        response = client.get(f"/?status={status}")
        assert response.status == 200
        assert shown in response.text
        assert not any(title in response.text for title in hidden)


def test_no_or_empty_status_lists_everything(client):
    _three_items(client)
    for path in ("/", "/?status="):
        response = client.get(path)
        assert response.status == 200
        assert all(title in response.text for title in ("Dune", "Emma", "Ulysses"))


def test_an_unknown_status_gets_400_with_the_escaped_value(client):
    response = client.get("/?status=lost")
    assert response.status == 400
    assert "Unknown status: lost" in response.text
    page = client.get("/?status=%3Cscript%3Ealert(1)%3C/script%3E")
    assert page.status == 400
    assert "<script>" not in page.text
    assert "Unknown status: &lt;script&gt;alert(1)&lt;/script&gt;" in page.text


def test_the_filters_nav_has_four_links_in_order(client):
    page = client.get("/").text
    start = page.index('<nav class="filters">')
    assert start < page.index('<ul class="items">')
    nav = page[start : page.index("</nav>", start)]
    assert re.findall(r'<a href="([^"]*)"[^>]*>([^<]*)</a>', nav) == [
        ("/", "All"),
        ("/?status=to-read", "To read"),
        ("/?status=reading", "Reading"),
        ("/?status=done", "Done"),
    ]


def test_only_the_current_filter_link_has_aria_current(client):
    for path, current in (
        ("/", "/"),
        ("/?status=", "/"),
        ("/?status=to-read", "/?status=to-read"),
        ("/?status=reading", "/?status=reading"),
        ("/?status=done", "/?status=done"),
    ):
        page = client.get(path).text
        nav = page[page.index('<nav class="filters">') : page.index("</nav>")]
        assert nav.count('aria-current="page"') == 1
        assert f'<a href="{current}" aria-current="page">' in nav


def test_a_filter_that_matches_nothing_says_so(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Dune" not in page
    assert "Nothing on the shelf yet." not in page


def test_the_filtered_list_only_answers_get(client):
    assert client.post("/?status=done", {}).status == 405


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}


def _rows(text):
    return re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", text)


def test_the_stats_page_on_an_empty_shelf(client):
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert '<table class="stats">' in response.text
    assert _rows(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


def test_the_stats_page_counts_each_status(client):
    for title in ("A", "B", "C", "D", "E"):
        client.post("/items", {"title": title})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})
    client.post("/items/4/status", {"status": "done"})
    assert _rows(client.get("/stats").text) == [("To read", "2"), ("Reading", "1"), ("Done", "2"), ("Total", "5")]


def test_every_page_links_to_the_stats_page(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/", "/items/1", "/nope", "/stats"):
        assert '<a href="/stats">Statistics</a>' in client.get(path).text


def test_the_stats_page_is_get_only(client):
    response = client.post("/stats", {})
    assert response.status == 405
    assert response.headers["allow"] == "GET"


def test_the_stats_page_shows_the_version(client):
    response = client.get("/stats")
    assert response.status == 200
    assert f"<footer>shelf {__version__}</footer>" in response.text
