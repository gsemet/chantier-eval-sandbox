import json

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
    assert client.post("/?status=done", {}).status == 405
    assert client.get("/items/1/status").status == 405
    assert client.get("/items/1/delete").status == 405
    assert client.post("/healthz", {}).status == 405


def test_a_query_string_is_not_part_of_the_path(client):
    assert client.get("/?status=done").status == 200


def _three(client):
    for title in ("Dune", "Emma", "Ulysses"):
        client.post("/items", {"title": title})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})


def test_each_status_filter_keeps_only_its_items(client):
    _three(client)
    for status, kept, dropped in (("to-read", "Dune", "Emma"), ("reading", "Emma", "Ulysses"), ("done", "Ulysses", "Dune")):
        page = client.get(f"/?status={status}").text
        assert client.get(f"/?status={status}").status == 200
        assert kept in page and dropped not in page


def test_an_absent_or_empty_status_shows_all(client):
    _three(client)
    for path in ("/", "/?status="):
        page = client.get(path).text
        assert all(t in page for t in ("Dune", "Emma", "Ulysses"))


def test_an_unknown_status_gets_400_and_is_escaped(client):
    response = client.get("/?status=<b>x</b>")
    assert response.status == 400
    assert "Unknown status: &lt;b&gt;x&lt;/b&gt;" in response.text
    assert "<b>" not in response.text
    assert client.get("/?status=lost").status == 400


def test_the_filters_nav_order_and_current_link(client):
    expected = (("", "All", "/"), ("to-read", "To read", "/?status=to-read"),
                ("reading", "Reading", "/?status=reading"), ("done", "Done", "/?status=done"))
    for current, label, _ in expected:
        page = client.get(f"/?status={current}" if current else "/").text
        nav = page.split('<nav class="filters">')[1].split("</nav>")[0]
        links = [f'<a href="{href}"' for _, _, href in expected]
        positions = [nav.index(link) for link in links]
        assert positions == sorted(positions)
        assert nav.count("aria-current") == 1
        assert f'aria-current="page">{label}</a>' in nav


def test_a_filter_matching_nothing_shows_the_message(client):
    client.post("/items", {"title": "Dune"})
    page = client.get("/?status=done").text
    assert "No items with this status." in page
    assert "Dune" not in page


def test_the_invalid_form_page_still_has_the_nav(client):
    response = client.post("/items", {"title": ""})
    assert response.status == 400
    assert '<nav class="filters">' in response.text
    assert response.text.count("aria-current") == 1


def test_the_stylesheet(client):
    response = client.get("/static/style.css")
    assert response.status == 200
    assert response.headers["content-type"].startswith("text/css")


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status == 200
    assert json.loads(response.text) == {"status": "ok", "version": __version__}


def test_the_stats_page_lists_four_rows_in_order(client):
    response = client.get("/stats")
    assert response.status == 200
    assert "<h1>Statistics</h1>" in response.text
    assert '<table class="stats">' in response.text
    labels = ["To read", "Reading", "Done", "Total"]
    positions = [response.text.index(f"<th>{label}</th>") for label in labels]
    assert positions == sorted(positions)
    assert response.text.count("<th>") == 4


def test_the_stats_of_an_empty_shelf_are_zeros(client):
    text = client.get("/stats").text
    for label in ("To read", "Reading", "Done", "Total"):
        assert f"<tr><th>{label}</th><td>0</td></tr>" in text


def test_the_stats_count_items_per_status(client):
    for title in ("A", "B", "C", "D"):
        client.post("/items", {"title": title, "url": ""})
    client.post("/items/2/status", {"status": "reading"})
    client.post("/items/3/status", {"status": "done"})
    client.post("/items/4/status", {"status": "done"})
    text = client.get("/stats").text
    assert "<tr><th>To read</th><td>1</td></tr>" in text
    assert "<tr><th>Reading</th><td>1</td></tr>" in text
    assert "<tr><th>Done</th><td>2</td></tr>" in text
    assert "<tr><th>Total</th><td>4</td></tr>" in text


def test_every_page_links_to_the_stats(client):
    assert '<a href="/stats">Statistics</a>' in client.get("/").text


def test_posting_to_stats_gets_405(client):
    response = client.post("/stats", {})
    assert response.status == 405
    assert response.headers["allow"] == "GET"


def test_the_stats_page_shows_the_version_in_the_footer(client):
    assert f"<footer>shelf {__version__}</footer>" in client.get("/stats").text
