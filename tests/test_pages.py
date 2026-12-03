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


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}


def _shelf(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items", {"title": "Emma"})
    client.post("/items", {"title": "Ulysses"})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})


def _titles(page):
    return [t for t in ("Dune", "Emma", "Ulysses") if t in page.split("</nav>", 1)[1].split("<h2>", 1)[0]]


def test_each_status_filter_lists_only_its_items(client):
    _shelf(client)
    for status, title in (("to-read", "Dune"), ("reading", "Emma"), ("done", "Ulysses")):
        response = client.get(f"/?status={status}")
        assert response.status == 200
        assert _titles(response.text) == [title]


def test_no_or_empty_status_lists_all_items(client):
    _shelf(client)
    assert _titles(client.get("/").text) == ["Dune", "Emma", "Ulysses"]
    assert _titles(client.get("/?status=").text) == ["Dune", "Emma", "Ulysses"]


def test_an_unknown_status_gets_400_with_the_escaped_message(client):
    _shelf(client)
    response = client.get("/?status=lost")
    assert response.status == 400
    assert "Unknown status: lost" in response.text
    page = client.get("/?status=%3Cscript%3Ex%3C/script%3E")
    assert page.status == 400
    assert "<script>x" not in page.text
    assert "Unknown status: &lt;script&gt;x&lt;/script&gt;" in page.text


def test_the_filter_nav_has_four_links_in_order(client):
    page = client.get("/").text
    nav = page.split('<nav class="filters">', 1)[1].split("</nav>", 1)[0]
    hrefs = re.findall(r'<a href="([^"]*)"', nav)
    labels = re.findall(r">([^<]+)</a>", nav)
    assert hrefs == ["/", "/?status=to-read", "/?status=reading", "/?status=done"]
    assert labels == ["All", "To read", "Reading", "Done"]
    assert page.index('<nav class="filters">') < page.index('<ul class="items">')


def test_aria_current_is_on_exactly_the_current_link(client):
    for path, current in (
        ("/", "/"),
        ("/?status=", "/"),
        ("/?status=to-read", "/?status=to-read"),
        ("/?status=reading", "/?status=reading"),
        ("/?status=done", "/?status=done"),
    ):
        nav = client.get(path).text.split('<nav class="filters">', 1)[1].split("</nav>", 1)[0]
        links = re.findall(r"<a [^>]*>", nav)
        assert len(links) == 4
        marked = [re.search(r'href="([^"]*)"', a).group(1) for a in links if 'aria-current="page"' in a]
        assert marked == [current]


def test_a_filter_that_matches_nothing_says_so(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/?status=done")
    assert response.status == 200
    assert "No items with this status." in response.text
    assert "Nothing on the shelf yet." not in response.text
    assert "No items with this status." not in client.get("/").text


def test_the_filter_works_only_on_get(client):
    assert client.post("/?status=done", {}).status == 405


def _stats_rows(page):
    return re.findall(r"<tr><th>([^<]*)</th><td>([^<]*)</td></tr>", page)


def test_stats_on_an_empty_shelf_shows_four_zeros(client):
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert '<table class="stats">' in response.text
    assert _stats_rows(response.text) == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


def test_stats_counts_each_status_and_the_total(client):
    for title in ("A", "B", "C", "D", "E", "F"):
        client.post("/items", {"title": title})
    client.post("/items/3/status", {"status": "reading"})
    for item_id in (4, 5, 6):
        client.post(f"/items/{item_id}/status", {"status": "done"})
    rows = _stats_rows(client.get("/stats").text)
    assert rows == [("To read", "2"), ("Reading", "1"), ("Done", "3"), ("Total", "6")]


def test_every_page_links_to_the_statistics(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/", "/stats", "/items/1", "/nope"):
        assert '<a href="/stats">Statistics</a>' in client.get(path).text, path


def test_the_site_nav_is_not_the_filter_nav(client):
    assert client.get("/stats").text.count('<nav class="filters">') == 0
    assert client.get("/").text.count('<nav class="filters">') == 1


def test_stats_works_only_on_get(client):
    response = client.post("/stats", {})
    assert response.status == 405
    assert response.headers["allow"] == "GET"


def test_the_stats_footer_shows_the_version(client):
    assert f"<footer>shelf {__version__}</footer>" in client.get("/stats").text
