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


class VideosServiceError(Exception):
    """Raised when studio-videos is unreachable or returns an unexpected error.

    Callers should return 502 to their own clients; a 404 from studio-videos
    does NOT raise this — it returns None / empty dict so callers can
    distinguish "video doesn't exist" from "service is down".
    """


def _videos_url() -> str:
    return os.environ.get("VIDEOS_API_URL", "http://localhost:5003")


def bulk_snapshots(ids: list[int], organization: str) -> dict[int, VideoSnapshot]:
    """POST /videos/snapshots; returns map of id → snapshot for found IDs.

    Raises VideosServiceError if the service is unreachable or returns an
    unexpected HTTP error. Returns an empty dict only if no IDs are given.
    """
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
    except requests.exceptions.ConnectionError as exc:
        raise VideosServiceError("studio-videos is unreachable") from exc
    except requests.exceptions.Timeout as exc:
        raise VideosServiceError("studio-videos timed out") from exc
    except requests.exceptions.HTTPError as exc:
        raise VideosServiceError("studio-videos returned an error") from exc
    except ValueError:
        return {}


def get_snapshot(video_id: int, organization: str) -> VideoSnapshot | None:
    """GET /videos/{id}/snapshot; returns None when the video does not exist (404).

    Raises VideosServiceError if the service is unreachable or returns an
    unexpected HTTP error.
    """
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
    except requests.exceptions.ConnectionError as exc:
        raise VideosServiceError("studio-videos is unreachable") from exc
    except requests.exceptions.Timeout as exc:
        raise VideosServiceError("studio-videos timed out") from exc
    except requests.exceptions.HTTPError as exc:
        raise VideosServiceError("studio-videos returned an error") from exc
    except ValueError:
        return None
