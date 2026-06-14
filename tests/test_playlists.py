"""Route tests for /playlists + items + reorder."""

from __future__ import annotations

import json
from unittest.mock import patch

HEADERS = {"X-Organization": "default", "Content-Type": "application/json"}


def video_snapshot(video_id: int = 42, title: str = "Linked Video") -> dict:
    return {
        "id": video_id,
        "title": title,
        "slug": title.lower().replace(" ", "-"),
        "youtube_video_id": "abc123",
        "duration_seconds": 600,
        "status": "published",
    }


def post_playlist(client, payload: dict) -> dict:
    resp = client.post("/playlists/", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def add_item(client, playlist_id: int, payload: dict) -> dict:
    resp = client.post(
        f"/playlists/{playlist_id}/items",
        data=json.dumps(payload),
        headers=HEADERS,
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


# ---------------------------------------------------------------------------
# Playlist list
# ---------------------------------------------------------------------------


def test_list_empty(client, default_org):
    resp = client.get("/playlists/", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_list_filter_status(client, default_org):
    post_playlist(client, {"title": "Alpha", "status": "planning"})
    post_playlist(client, {"title": "Beta", "status": "assembling"})

    resp = client.get("/playlists/?status=planning", headers=HEADERS)
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["title"] == "Alpha"


def test_list_filter_visibility(client, default_org):
    post_playlist(client, {"title": "Pub", "visibility": "public"})
    post_playlist(client, {"title": "Priv", "visibility": "private"})

    resp = client.get("/playlists/?visibility=private", headers=HEADERS)
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["title"] == "Priv"


def test_list_search(client, default_org):
    post_playlist(client, {"title": "Python Series"})
    post_playlist(client, {"title": "Go Modules"})

    resp = client.get("/playlists/?q=python", headers=HEADERS)
    data = resp.get_json()
    assert len(data) == 1
    assert "Python" in data[0]["title"]


def test_list_invalid_status(client, default_org):
    resp = client.get("/playlists/?status=bogus", headers=HEADERS)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Playlist create
# ---------------------------------------------------------------------------


def test_create_basic(client, default_org):
    p = post_playlist(client, {"title": "My Playlist"})
    assert p["title"] == "My Playlist"
    assert p["slug"] == "my-playlist"
    assert p["id"] > 0


def test_create_slug_collision(client, default_org):
    p1 = post_playlist(client, {"title": "Collision"})
    p2 = post_playlist(client, {"title": "Collision"})
    assert p1["slug"] == "collision"
    assert p2["slug"] == "collision-1"


def test_create_missing_title(client, default_org):
    resp = client.post("/playlists/", data=json.dumps({}), headers=HEADERS)
    assert resp.status_code == 400


def test_create_invalid_status(client, default_org):
    resp = client.post(
        "/playlists/", data=json.dumps({"title": "X", "status": "bogus"}), headers=HEADERS
    )
    assert resp.status_code == 400


def test_create_invalid_visibility(client, default_org):
    resp = client.post(
        "/playlists/", data=json.dumps({"title": "X", "visibility": "secret"}), headers=HEADERS
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Playlist detail
# ---------------------------------------------------------------------------


def test_get_playlist(client, default_org):
    p = post_playlist(client, {"title": "Detail Test"})
    resp = client.get(f"/playlists/{p['id']}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json()["id"] == p["id"]


def test_get_not_found(client, default_org):
    resp = client.get("/playlists/9999", headers=HEADERS)
    assert resp.status_code == 404


def test_update_playlist(client, default_org):
    p = post_playlist(client, {"title": "Original"})
    resp = client.put(
        f"/playlists/{p['id']}",
        data=json.dumps({"title": "Updated", "status": "assembling"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["title"] == "Updated"
    assert data["status"] == "assembling"
    assert data["slug"] == "updated"


def test_update_invalid_status(client, default_org):
    p = post_playlist(client, {"title": "X"})
    resp = client.put(
        f"/playlists/{p['id']}",
        data=json.dumps({"status": "bogus"}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_delete_playlist(client, default_org):
    p = post_playlist(client, {"title": "To Delete"})
    resp = client.delete(f"/playlists/{p['id']}", headers=HEADERS)
    assert resp.status_code == 204
    assert client.get(f"/playlists/{p['id']}", headers=HEADERS).status_code == 404


def test_delete_published_guard(client, default_org):
    p = post_playlist(client, {"title": "Published"})
    client.put(f"/playlists/{p['id']}", data=json.dumps({"status": "published"}), headers=HEADERS)
    resp = client.delete(f"/playlists/{p['id']}", headers=HEADERS)
    assert resp.status_code == 409


def test_archive_playlist(client, default_org):
    p = post_playlist(client, {"title": "Archive Me"})
    resp = client.post(f"/playlists/{p['id']}/archive", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "archived"


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------


def test_items_empty(client, default_org):
    p = post_playlist(client, {"title": "Items Test"})
    resp = client.get(f"/playlists/{p['id']}/items", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_add_placeholder(client, default_org):
    p = post_playlist(client, {"title": "Items Playlist"})
    item = add_item(client, p["id"], {"title": "Placeholder Video"})
    assert item["cached_title"] == "Placeholder Video"
    assert item["video_ref_id"] is None
    assert item["position"] == 1


def test_add_linked(client, default_org):
    p = post_playlist(client, {"title": "Linked Playlist"})
    with patch("app.routes_playlists.get_snapshot", return_value=video_snapshot()) as get_snapshot:
        item = add_item(client, p["id"], {"video_ref_id": 42, "title": "Ignored Client Title"})

    get_snapshot.assert_called_once_with(42, "default")
    assert item["video_ref_id"] == 42
    assert item["cached_title"] == "Linked Video"
    assert item["cached_status"] == "published"
    assert item["position"] == 1


def test_add_linked_rejects_video_from_other_org(client, default_org):
    p = post_playlist(client, {"title": "Linked Playlist"})
    with patch("app.routes_playlists.get_snapshot", return_value=None):
        resp = client.post(
            f"/playlists/{p['id']}/items",
            data=json.dumps({"video_ref_id": 42, "title": "Linked Video"}),
            headers=HEADERS,
        )

    assert resp.status_code == 404


def test_items_positions_sequential(client, default_org):
    p = post_playlist(client, {"title": "Sequential"})
    add_item(client, p["id"], {"title": "A"})
    add_item(client, p["id"], {"title": "B"})
    add_item(client, p["id"], {"title": "C"})

    items = client.get(f"/playlists/{p['id']}/items", headers=HEADERS).get_json()
    assert [i["position"] for i in items] == [1, 2, 3]


def test_add_item_missing_ref_and_title(client, default_org):
    p = post_playlist(client, {"title": "Validation"})
    resp = client.post(
        f"/playlists/{p['id']}/items",
        data=json.dumps({}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


def test_edit_item(client, default_org):
    p = post_playlist(client, {"title": "Edit Items"})
    item = add_item(client, p["id"], {"title": "Old Title"})
    with patch(
        "app.routes_playlists.get_snapshot",
        return_value=video_snapshot(99, "Snapshot Title"),
    ) as get_snapshot:
        resp = client.put(
            f"/playlists/{p['id']}/items/{item['id']}",
            data=json.dumps({"title": "New Title", "video_ref_id": 99}),
            headers=HEADERS,
        )

    get_snapshot.assert_called_once_with(99, "default")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["cached_title"] == "New Title"
    assert data["video_ref_id"] == 99


def test_delete_item_compacts_positions(client, default_org):
    p = post_playlist(client, {"title": "Delete Compact"})
    a = add_item(client, p["id"], {"title": "A"})
    add_item(client, p["id"], {"title": "B"})
    add_item(client, p["id"], {"title": "C"})

    client.delete(f"/playlists/{p['id']}/items/{a['id']}", headers=HEADERS)

    items = client.get(f"/playlists/{p['id']}/items", headers=HEADERS).get_json()
    assert [i["position"] for i in items] == [1, 2]


# ---------------------------------------------------------------------------
# Reorder
# ---------------------------------------------------------------------------


def test_reorder(client, default_org):
    p = post_playlist(client, {"title": "Reorder"})
    a = add_item(client, p["id"], {"title": "A"})
    b = add_item(client, p["id"], {"title": "B"})
    c = add_item(client, p["id"], {"title": "C"})

    resp = client.put(
        f"/playlists/{p['id']}/items/order",
        data=json.dumps({"ids": [c["id"], a["id"], b["id"]]}),
        headers=HEADERS,
    )
    assert resp.status_code == 200

    items = client.get(f"/playlists/{p['id']}/items", headers=HEADERS).get_json()
    titles = [i["cached_title"] for i in items]
    assert titles == ["C", "A", "B"]


def test_reorder_wrong_ids(client, default_org):
    p = post_playlist(client, {"title": "Bad Reorder"})
    add_item(client, p["id"], {"title": "Only Item"})

    resp = client.put(
        f"/playlists/{p['id']}/items/order",
        data=json.dumps({"ids": [9999]}),
        headers=HEADERS,
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Audit records — item update and reorder (Q7)
# ---------------------------------------------------------------------------


def _get_audit_model(app):
    """Return the AuditEvent class already registered with the app's db."""
    from app.models import db
    return next(
        m.class_
        for m in db.Model.registry.mappers
        if m.local_table.name == "audit_events"
    )


def test_item_update_creates_audit_record(client, app, default_org):
    """PUT /playlists/{id}/items/{id} must emit an 'updated' audit event."""
    p = post_playlist(client, {"title": "Audit Playlist"})
    item = add_item(client, p["id"], {"title": "Original Title"})

    resp = client.put(
        f"/playlists/{p['id']}/items/{item['id']}",
        data=json.dumps({"title": "New Title", "notes": "my note"}),
        headers=HEADERS,
    )
    assert resp.status_code == 200

    AuditEvent = _get_audit_model(app)
    with app.app_context():
        events = AuditEvent.query.filter_by(
            entity_type="playlist_item",
            entity_id=str(item["id"]),
            action="updated",
        ).all()
    assert len(events) == 1
    assert events[0].changes["before"]["cached_title"] == "Original Title"
    assert events[0].changes["after"]["cached_title"] == "New Title"
    assert events[0].changes["after"]["notes"] == "my note"


def test_item_update_records_before_state(client, app, default_org):
    """before dict must reflect state prior to the update, not after."""
    p = post_playlist(client, {"title": "Before State"})
    item = add_item(client, p["id"], {"title": "First", "notes": "old note"})

    # First update to set notes
    client.put(
        f"/playlists/{p['id']}/items/{item['id']}",
        data=json.dumps({"notes": "old note"}),
        headers=HEADERS,
    )
    # Second update — changes title only
    client.put(
        f"/playlists/{p['id']}/items/{item['id']}",
        data=json.dumps({"title": "Second"}),
        headers=HEADERS,
    )

    AuditEvent = _get_audit_model(app)
    with app.app_context():
        events = AuditEvent.query.filter_by(
            entity_type="playlist_item",
            entity_id=str(item["id"]),
            action="updated",
        ).order_by(AuditEvent.id).all()
    assert len(events) == 2
    # Second event's before should have the title from after the first update
    assert events[1].changes["before"]["cached_title"] == "First"
    assert events[1].changes["after"]["cached_title"] == "Second"


def test_reorder_creates_audit_record(client, app, default_org):
    """PUT .../items/order must emit a 'reordered_items' audit event on the playlist."""
    p = post_playlist(client, {"title": "Reorder Audit"})
    a = add_item(client, p["id"], {"title": "A"})
    b = add_item(client, p["id"], {"title": "B"})
    c = add_item(client, p["id"], {"title": "C"})

    new_order = [c["id"], a["id"], b["id"]]
    resp = client.put(
        f"/playlists/{p['id']}/items/order",
        data=json.dumps({"ids": new_order}),
        headers=HEADERS,
    )
    assert resp.status_code == 200

    AuditEvent = _get_audit_model(app)
    with app.app_context():
        events = AuditEvent.query.filter_by(
            entity_type="playlist",
            entity_id=str(p["id"]),
            action="reordered_items",
        ).all()
    assert len(events) == 1
    # before should have original insertion order
    assert events[0].changes["before"]["order"] == [a["id"], b["id"], c["id"]]
    assert events[0].changes["after"]["order"] == new_order
