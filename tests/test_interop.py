"""Phase 2 interop tests: refresh-items, export, import."""

from __future__ import annotations

import json
from unittest.mock import patch

HEADERS = {"X-Organization": "default", "Content-Type": "application/json"}

# ---------------------------------------------------------------------------
# Snapshot contract fixture — matches studio-videos _snap() output exactly.
# If this shape changes, studio-videos and studio-playlists must be updated
# together (bump both and commit atomically).
# ---------------------------------------------------------------------------

SNAPSHOT_CONTRACT = {
    "id": 42,
    "title": "Intro to Python",
    "slug": "intro-to-python",
    "youtube_video_id": "abc123",
    "duration_seconds": 600,
    "status": "published",
}

SNAPSHOT_CONTRACT_KEYS = frozenset(SNAPSHOT_CONTRACT.keys())


def test_snapshot_contract_shape():
    """Contract: exactly these six keys, no more, no less."""
    assert SNAPSHOT_CONTRACT_KEYS == {
        "id", "title", "slug", "youtube_video_id", "duration_seconds", "status"
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def post_playlist(client, payload):
    resp = client.post("/playlists/", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 201
    return resp.get_json()


def add_item(client, playlist_id, payload):
    if payload.get("video_ref_id"):
        snap = SNAPSHOT_CONTRACT | {
            "id": payload["video_ref_id"],
            "title": payload.get("title") or SNAPSHOT_CONTRACT["title"],
        }
        with patch("app.routes_playlists.get_snapshot", return_value=snap):
            resp = client.post(
                f"/playlists/{playlist_id}/items",
                data=json.dumps(payload),
                headers=HEADERS,
            )
    else:
        resp = client.post(
            f"/playlists/{playlist_id}/items", data=json.dumps(payload), headers=HEADERS
        )
    assert resp.status_code == 201
    return resp.get_json()


# ---------------------------------------------------------------------------
# Refresh items
# ---------------------------------------------------------------------------


def test_refresh_items_updates_cache(client, default_org):
    p = post_playlist(client, {"title": "Refresh Test"})
    add_item(client, p["id"], {"video_ref_id": 42, "title": "Old Title"})

    mock_snaps = {42: SNAPSHOT_CONTRACT}
    with patch("app.routes_playlists.bulk_snapshots", return_value=mock_snaps) as bulk:
        resp = client.post(f"/playlists/{p['id']}/refresh-items", headers=HEADERS)

    bulk.assert_called_once_with([42], "default")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["refreshed"] == 1
    assert body["items"][0]["status"] == "refreshed"

    # Verify cache was written
    items = client.get(f"/playlists/{p['id']}/items", headers=HEADERS).get_json()
    assert items[0]["cached_title"] == "Intro to Python"
    assert items[0]["cached_duration_seconds"] == 600
    assert items[0]["cached_status"] == "published"


def test_refresh_items_missing_video(client, default_org):
    p = post_playlist(client, {"title": "Missing Video"})
    add_item(client, p["id"], {"video_ref_id": 999, "title": "Gone"})

    with patch("app.routes_playlists.bulk_snapshots", return_value={}):
        resp = client.post(f"/playlists/{p['id']}/refresh-items", headers=HEADERS)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["items"][0]["status"] == "missing"
    assert body["refreshed"] == 0


def test_refresh_items_placeholder_skipped(client, default_org):
    p = post_playlist(client, {"title": "Placeholder"})
    add_item(client, p["id"], {"title": "Not linked yet"})

    with patch("app.routes_playlists.bulk_snapshots", return_value={}):
        resp = client.post(f"/playlists/{p['id']}/refresh-items", headers=HEADERS)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["items"][0]["status"] == "placeholder"
    assert body["refreshed"] == 0


def test_refresh_items_404(client, default_org):
    resp = client.post("/playlists/9999/refresh-items", headers=HEADERS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


def test_export_playlist(client, default_org):
    p = post_playlist(client, {"title": "Export Me", "description": "desc"})
    add_item(client, p["id"], {"video_ref_id": 1, "title": "Vid A"})
    add_item(client, p["id"], {"title": "Placeholder B"})

    resp = client.get(f"/playlists/{p['id']}/export", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["title"] == "Export Me"
    assert data["description"] == "desc"
    assert len(data["items"]) == 2
    assert data["items"][0]["position"] == 1
    assert data["items"][0]["video_ref_id"] == 1
    assert data["items"][1]["video_ref_id"] is None


def test_export_not_found(client, default_org):
    resp = client.get("/playlists/9999/export", headers=HEADERS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


def test_import_creates_playlist(client, default_org):
    payload = [{"title": "Imported Playlist", "status": "planning"}]
    resp = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 200
    results = resp.get_json()
    assert results[0]["action"] == "created"
    assert results[0]["slug"] == "imported-playlist"


def test_import_idempotent(client, default_org):
    payload = [{"title": "Idempotent"}]
    client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)
    resp = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 200
    assert resp.get_json()[0]["action"] == "updated"


def test_import_with_items(client, default_org):
    payload = [{
        "title": "With Items",
        "items": [
            {"position": 1, "video_ref_id": 10, "cached_title": "Vid 1"},
            {"position": 2, "video_ref_id": None, "cached_title": "Placeholder"},
        ],
    }]
    resp = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 200
    result = resp.get_json()[0]

    items = client.get(f"/playlists/{result['id']}/items", headers=HEADERS).get_json()
    assert len(items) == 2
    assert items[0]["video_ref_id"] == 10


def test_import_create_without_item_positions(client, default_org):
    """Items omitting 'position' on create default to 1-based list order."""
    payload = [{
        "title": "No Positions",
        "items": [
            {"video_ref_id": 10, "cached_title": "First"},
            {"cached_title": "Second"},
        ],
    }]
    resp = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)
    assert resp.status_code == 200
    result = resp.get_json()[0]
    assert result["action"] == "created"

    items = client.get(f"/playlists/{result['id']}/items", headers=HEADERS).get_json()
    assert [(i["position"], i["cached_title"]) for i in items] == [
        (1, "First"),
        (2, "Second"),
    ]


def test_import_preserves_migrated_from_id(client, default_org):
    payload = [{
        "title": "Migrated Playlist",
        "slug": "migrated-playlist",
        "extra": {"migrated_from_id": 5678},
    }]
    resp = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS)

    assert resp.status_code == 200
    result = resp.get_json()[0]
    get_resp = client.get(f"/playlists/{result['id']}", headers=HEADERS)
    assert get_resp.get_json()["extra"]["migrated_from_id"] == 5678


def test_import_not_array(client, default_org):
    resp = client.post(
        "/playlists/import", data=json.dumps({"title": "Not Array"}), headers=HEADERS
    )
    assert resp.status_code == 400


def test_import_missing_title(client, default_org):
    resp = client.post(
        "/playlists/import", data=json.dumps([{"description": "no title"}]), headers=HEADERS
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# R7: item reconciliation on import-update
# ---------------------------------------------------------------------------


def test_import_update_reconciles_items(client, default_org):
    """Re-importing an existing playlist with 'items' replaces its items."""
    payload = [{
        "title": "Reconcile Items",
        "items": [
            {"position": 1, "cached_title": "First"},
            {"position": 2, "cached_title": "Second"},
        ],
    }]
    r1 = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS).get_json()
    playlist_id = r1[0]["id"]

    updated_payload = [{
        "title": "Reconcile Items",
        "items": [
            {"position": 1, "cached_title": "Alpha"},
            {"position": 2, "cached_title": "Beta"},
            {"position": 3, "cached_title": "Gamma"},
        ],
    }]
    r2 = client.post("/playlists/import", data=json.dumps(updated_payload), headers=HEADERS)
    assert r2.status_code == 200
    assert r2.get_json()[0]["action"] == "updated"

    items = client.get(f"/playlists/{playlist_id}/items", headers=HEADERS).get_json()
    assert len(items) == 3
    assert [i["cached_title"] for i in items] == ["Alpha", "Beta", "Gamma"]


def test_import_update_without_items_key_leaves_items_intact(client, default_org):
    """Re-importing without 'items' key must not clear existing items."""
    payload = [{
        "title": "Keep Items",
        "items": [{"position": 1, "cached_title": "Keeper"}],
    }]
    r1 = client.post("/playlists/import", data=json.dumps(payload), headers=HEADERS).get_json()
    playlist_id = r1[0]["id"]

    # Re-import same playlist without 'items' key — only title update
    r2 = client.post(
        "/playlists/import",
        data=json.dumps([{"title": "Keep Items", "status": "assembling"}]),
        headers=HEADERS,
    )
    assert r2.status_code == 200

    items = client.get(f"/playlists/{playlist_id}/items", headers=HEADERS).get_json()
    assert len(items) == 1
    assert items[0]["cached_title"] == "Keeper"
