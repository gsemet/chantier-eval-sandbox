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


def _stats_rows(page):
    return re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", page)


def test_the_stats_page_counts_by_status(client):
    client.post("/items", {"title": "A"})
    client.post("/items", {"title": "B"})
    client.post("/items", {"title": "C"})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert '<table class="stats">' in response.text
    assert _stats_rows(response.text) == [("To read", "1"), ("Reading", "1"), ("Done", "1"), ("Total", "3")]
    assert __version__ in response.text  # the footer


def test_the_stats_page_of_an_empty_shelf_shows_zeros(client):
    rows = _stats_rows(client.get("/stats").text)
    assert rows == [("To read", "0"), ("Reading", "0"), ("Done", "0"), ("Total", "0")]


def test_every_page_links_to_the_stats(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/", "/items/1", "/stats", "/nope"):
        assert '<a href="/stats">Statistics</a>' in client.get(path).text


def test_posting_to_the_stats_gets_405(client):
    assert client.post("/stats", {}).status == 405


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}


def _three(client):
    for title in ("Dune", "Emma", "Ulysses"):
        client.post("/items", {"title": title})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})


def test_the_status_filter_keeps_only_matching_items(client):
    _three(client)
    for status, kept in (("to-read", "Dune"), ("reading", "Emma"), ("done", "Ulysses")):
        response = client.get(f"/?status={status}")
        page = response.text
        assert response.status == 200
        assert kept in page
        assert not any(o in page for o in ("Dune", "Emma", "Ulysses") if o != kept)


def test_no_or_empty_status_shows_everything(client):
    _three(client)
    for path in ("/", "/?status="):
        page = client.get(path).text
        assert all(t in page for t in ("Dune", "Emma", "Ulysses"))


def test_an_unknown_status_gets_400_with_the_escaped_value(client):
    response = client.get("/?status=<b>x</b>")
    assert response.status == 400
    assert "Unknown status: &lt;b&gt;x&lt;/b&gt;" in response.text
    assert "<b>x" not in response.text


def test_the_filters_nav_marks_only_the_current_link(client):
    expected = [("All", "/", ""), ("To read", "/?status=to-read", "to-read"),
                ("Reading", "/?status=reading", "reading"), ("Done", "/?status=done", "done")]
    for path, current in (("/", ""), ("/?status=to-read", "to-read"), ("/?status=reading", "reading"),
                          ("/?status=done", "done")):
        page = client.get(path).text
        start = page.index('<nav class="filters">')
        nav = page[start:page.index("</nav>", start)]
        assert page.index('<nav class="filters">') < page.index("<ul")
        assert nav.count("aria-current") == 1
        positions = []
        for label, href, value in expected:
            link = f'<a href="{href}"' + (' aria-current="page"' if value == current else "") + f">{label}</a>"
            assert link in nav
            positions.append(nav.index(link))
        assert positions == sorted(positions)


def test_a_filter_that_matches_nothing_says_so(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page and "Dune" not in page


def test_the_filtered_index_only_answers_get(client):
    assert client.post("/?status=done", {}).status == 405
