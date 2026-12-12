import json

JSON = "application/json; charset=utf-8"


def test_the_list_is_an_empty_array_on_an_empty_shelf(client):
    r = client.get("/api/items")
    assert r.status == 200
    assert json.loads(r.text) == []


def test_the_list_has_the_json_content_type(client):
    assert client.get("/api/items").headers["content-type"] == JSON


def test_the_list_gives_every_item_in_id_order(client):
    client.post("/items", {"title": "First"})
    client.post("/items", {"title": "Second", "url": "https://example.com"})
    data = json.loads(client.get("/api/items").text)
    assert [i["id"] for i in data] == [1, 2]
    assert [i["title"] for i in data] == ["First", "Second"]


def test_an_item_has_its_fields(client):
    client.post("/items", {"title": "A book", "url": "https://example.com"})
    item = json.loads(client.get("/api/items").text)[0]
    assert item["id"] == 1
    assert item["url"] == "https://example.com"
    assert item["status"] == "to-read"
    assert len(item["added"]) == 10 and item["added"][4] == "-" and item["added"][7] == "-"


def test_an_item_without_a_link_has_a_null_url(client):
    client.post("/items", {"title": "A book"})
    assert json.loads(client.get("/api/items").text)[0]["url"] is None


def test_titles_are_not_html_escaped(client):
    client.post("/items", {"title": "<b>Tom & \"Jerry\"</b>"})
    assert json.loads(client.get("/api/items").text)[0]["title"] == "<b>Tom & \"Jerry\"</b>"


def test_one_item_by_id(client):
    client.post("/items", {"title": "First"})
    client.post("/items", {"title": "Second"})
    r = client.get("/api/items/2")
    assert r.status == 200
    assert r.headers["content-type"] == JSON
    assert json.loads(r.text)["title"] == "Second"


def test_an_unknown_id_is_a_json_404(client):
    r = client.get("/api/items/99")
    assert r.status == 404
    assert r.headers["content-type"] == JSON
    assert json.loads(r.text) == {"error": "not found"}


def test_another_method_on_the_list_gets_405(client):
    assert client.post("/api/items", {"title": "x"}).status == 405


def test_another_method_on_an_item_gets_405(client):
    client.post("/items", {"title": "x"})
    assert client.post("/api/items/1", {}).status == 405


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
