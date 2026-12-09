import datetime
import json

JSON = "application/json; charset=utf-8"


def test_all_items_as_a_json_array_in_id_order(client, shelf_data):
    client.post("/items", {"title": "Dune", "url": "https://example.com/dune"})
    client.post("/items", {"title": "Emma"})
    data = json.loads(shelf_data.read_text(encoding="utf-8"))
    data["items"].reverse()
    shelf_data.write_text(json.dumps(data), encoding="utf-8")
    response = client.get("/api/items")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    today = datetime.date.today().isoformat()
    assert json.loads(response.text) == [
        {"id": 1, "title": "Dune", "url": "https://example.com/dune", "status": "to-read", "added": today},
        {"id": 2, "title": "Emma", "url": None, "status": "to-read", "added": today},
    ]


def test_an_empty_shelf_is_an_empty_array(client):
    response = client.get("/api/items")
    assert response.status == 200
    assert json.loads(response.text) == []


def test_one_item_as_a_json_object(client):
    client.post("/items", {"title": "Dune"})
    response = client.get("/api/items/1")
    assert response.status == 200
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == json.loads(client.get("/api/items").text)[0]


def test_an_unknown_item_gets_404_as_json(client):
    response = client.get("/api/items/99")
    assert response.status == 404
    assert response.headers["content-type"] == JSON
    assert json.loads(response.text) == {"error": "not found"}


def test_a_deleted_item_gets_404_as_json(client):
    client.post("/items", {"title": "Dune"})
    client.post("/items/1/delete", {})
    response = client.get("/api/items/1")
    assert response.status == 404
    assert json.loads(response.text) == {"error": "not found"}


def test_other_methods_get_405(client):
    client.post("/items", {"title": "Dune"})
    for path in ("/api/items", "/api/items/1", "/api/items/99"):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            response = client._call(method, path)
            assert (response.status, response.headers["allow"]) == (405, "GET"), (method, path)


def test_titles_are_given_as_entered(client):
    title = '<b> & "quotes" été'
    client.post("/items", {"title": title})
    assert json.loads(client.get("/api/items").text)[0]["title"] == title
    assert json.loads(client.get("/api/items/1").text)["title"] == title


def test_the_list_page_links_to_the_json(client):
    assert '<a href="/api/items">JSON</a>' in client.get("/").text
