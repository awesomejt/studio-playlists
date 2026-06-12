"""Thin client for studio-videos snapshot API."""

from __future__ import annotations

import os
from typing import TypedDict

import requests


class VideoSnapshot(TypedDict):
    id: int
    title: str
    slug: str
    youtube_video_id: str | None
    duration_seconds: int | None
    status: str


def _videos_url() -> str:
    return os.environ.get("VIDEOS_API_URL", "http://localhost:5003")


def bulk_snapshots(ids: list[int], organization: str) -> dict[int, VideoSnapshot]:
    """POST /videos/snapshots; returns map of id → snapshot for found IDs."""
    if not ids:
        return {}
    url = f"{_videos_url()}/videos/snapshots"
    try:
        resp = requests.post(
            url,
            json={"ids": ids},
            headers={"X-Organization": organization},
            timeout=5,
        )
        resp.raise_for_status()
        return {s["id"]: s for s in resp.json()}
    except (requests.RequestException, ValueError):
        return {}


def get_snapshot(video_id: int, organization: str) -> VideoSnapshot | None:
    """GET /videos/{id}/snapshot; returns None on any error."""
    url = f"{_videos_url()}/videos/{video_id}/snapshot"
    try:
        resp = requests.get(
            url,
            headers={"X-Organization": organization},
            timeout=5,
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError):
        return None
