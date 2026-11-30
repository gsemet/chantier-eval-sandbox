import json

from shelf import store


def test_a_missing_file_is_an_empty_shelf(shelf_data):
    assert not shelf_data.exists()
    assert store.load() == []


def test_add_numbers_items_from_one_and_defaults_the_status():
    first = store.add("A book", "https://example.com")
    second = store.add("Another")
    assert (first["id"], second["id"]) == (1, 2)
    assert first["status"] == "to-read"
    assert len(first["added"]) == 10 and first["added"][4] == "-"


def test_items_survive_a_reload_and_the_save_leaves_no_temporary_file(shelf_data):
    store.add("Kept")
    data = json.loads(shelf_data.read_text(encoding="utf-8"))
    assert data["next_id"] == 2
    assert data["items"][0]["title"] == "Kept"
    assert [p.name for p in shelf_data.parent.iterdir()] == ["shelf.json"]


def test_delete_removes_item_and_preserves_next_id(shelf_data):
    assert store.delete(1) is None
    assert not shelf_data.exists()

    first = store.add("First")
    second = store.add("Second")
    assert store.delete(second["id"]) == second
    assert store.delete(second["id"]) is None
    assert store.load() == [first]

    store.set_status(first["id"], "reading")
    store.save(store.load())
    third = store.add("Third")
    assert third["id"] == 3


def test_legacy_list_format_is_accepted_on_read(shelf_data):
    legacy = [{"id": 3, "title": "Legacy", "url": "", "status": "to-read", "added": "2026-01-01"}]
    shelf_data.write_text(json.dumps(legacy), encoding="utf-8")

    assert store.load() == legacy
    added = store.add("Next")
    assert added["id"] == 4
    data = json.loads(shelf_data.read_text(encoding="utf-8"))
    assert data["next_id"] == 5 and len(data["items"]) == 2


def test_set_status_and_unknown_item():
    item = store.add("Book")
    assert store.set_status(item["id"], "done")["status"] == "done"
    assert store.get(item["id"])["status"] == "done"
    assert store.set_status(99, "done") is None
    assert store.get(99) is None


def test_the_data_file_defaults_to_shelf_json_here(monkeypatch, tmp_path):
    monkeypatch.delenv("SHELF_DATA")
    monkeypatch.chdir(tmp_path)
    store.add("Local")
    assert (tmp_path / "shelf.json").exists()
