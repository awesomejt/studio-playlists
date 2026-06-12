"""HTTP-level integration smoke tests for playlist routes."""

from __future__ import annotations

import json
from uuid import uuid4


def _json_headers() -> dict[str, str]:
    return {"Content-Type": "application/json"}


def test_playlist_placeholder_and_linked_item_smoke(client):
    suffix = uuid4().hex[:8]
    title = f"Integration Playlist {suffix}"

    playlist_resp = client.post(
        "/playlists/",
        content=json.dumps({"title": title, "visibility": "unlisted"}),
        headers=_json_headers(),
    )
    assert playlist_resp.status_code == 201
    playlist = playlist_resp.json()
    assert playlist["slug"] == f"integration-playlist-{suffix}"

    placeholder_resp = client.post(
        f"/playlists/{playlist['id']}/items",
        content=json.dumps({"title": "Placeholder Clip"}),
        headers=_json_headers(),
    )
    assert placeholder_resp.status_code == 201
    placeholder = placeholder_resp.json()
    assert placeholder["position"] == 1
    assert placeholder["video_ref_id"] is None

    linked_resp = client.post(
        f"/playlists/{playlist['id']}/items",
        content=json.dumps({"video_ref_id": 42}),
        headers=_json_headers(),
    )
    assert linked_resp.status_code == 201
    linked = linked_resp.json()
    assert linked["position"] == 2
    assert linked["cached_title"] == "Stub Video 42"
    assert linked["cached_duration_seconds"] == 420

    refresh_resp = client.post(f"/playlists/{playlist['id']}/refresh-items")
    assert refresh_resp.status_code == 200
    refresh = refresh_resp.json()
    assert refresh["refreshed"] == 1
    assert {row["status"] for row in refresh["items"]} == {"placeholder", "refreshed"}

    list_resp = client.get(f"/playlists/{playlist['id']}/items")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert [item["position"] for item in items] == [1, 2]

    export_resp = client.get(f"/playlists/{playlist['id']}/export")
    assert export_resp.status_code == 200
    exported = export_resp.json()
    assert exported["title"] == title
    assert len(exported["items"]) == 2
