import json

from cms.search_sync import build_bulk_body


def test_bulk_body_uses_slug_as_id():
    body = build_bulk_body("products", [{"slug": "a", "name": "A"}])
    lines = body.strip().split("\n")
    assert json.loads(lines[0]) == {"index": {"_index": "products", "_id": "a"}}
    assert json.loads(lines[1])["name"] == "A"
    assert body.endswith("\n")
