"""Tiny studio-videos snapshot stub for playlist integration tests."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def _snapshot(video_id: int) -> dict:
    return {
        "id": video_id,
        "title": f"Stub Video {video_id}",
        "slug": f"stub-video-{video_id}",
        "youtube_video_id": f"yt_{video_id}",
        "duration_seconds": video_id * 10,
        "status": "published",
    }


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, body) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/healthz":
            self._send_json(200, {"status": "ok"})
            return
        if path.startswith("/videos/") and path.endswith("/snapshot"):
            parts = path.strip("/").split("/")
            try:
                video_id = int(parts[1])
            except (IndexError, ValueError):
                self._send_json(404, {"message": "not found"})
                return
            self._send_json(200, _snapshot(video_id))
            return
        self._send_json(404, {"message": "not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/videos/snapshots":
            self._send_json(404, {"message": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"message": "invalid json"})
            return
        ids = body.get("ids") or []
        self._send_json(200, [_snapshot(int(video_id)) for video_id in ids])

    def log_message(self, format: str, *args) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 5003), Handler).serve_forever()
