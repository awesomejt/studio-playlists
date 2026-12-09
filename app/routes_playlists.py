"""Playlists CRUD, archive, items, reorder, refresh, export/import routes."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from flask import request
from flask_restx import Namespace, Resource
from studio_core.orgs import request_organization

from .contracts import register_models
from .models import Organization, Playlist, PlaylistItem, db
from .videos_client import VideosServiceError, bulk_snapshots, get_snapshot

_PLAYLIST_STATUSES = ("planning", "assembling", "publishing", "published", "archived")
_PLAYLIST_VISIBILITIES = ("public", "unlisted", "private")


def _slugify(text: str) -> str:
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug)
    return slug.strip("-")


def _unique_slug(title: str, org_id: int, exclude_id: int | None = None) -> str:
    base = _slugify(title)
    candidate = base
    counter = 1
    while True:
        q = Playlist.query.filter_by(organization_id=org_id, slug=candidate)
        if exclude_id:
            q = q.filter(Playlist.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base}-{counter}"
        counter += 1


def _get_org_or_abort(ns: Namespace, org_key: str):
    org = Organization.query.filter_by(key=org_key).first()
    if not org:
        ns.abort(404, f"Organization '{org_key}' not found")
    return org


def _snapshot(playlist: Playlist) -> dict:
    return {
        "id": playlist.id,
        "title": playlist.title,
        "slug": playlist.slug,
        "status": playlist.status,
        "visibility": playlist.visibility,
        "youtube_playlist_id": playlist.youtube_playlist_id,
    }


def _derived(playlist: Playlist) -> dict:
    """Compute derived totals from current items (in-memory, no extra query)."""
    items = playlist.items
    total_count = len(items)
    total_duration = sum(
        (i.cached_duration_seconds or 0) for i in items if i.video_ref_id
    )
    unpublished_linked = sum(
        1 for i in items if i.video_ref_id and i.cached_status not in ("published", None)
    )
    return {
        "item_count": total_count,
        "total_duration_seconds": total_duration,
        "unpublished_linked_count": unpublished_linked,
    }


def _validate_video_ref_or_abort(ns: Namespace, video_ref_id: int, org_key: str):
    try:
        snap = get_snapshot(video_ref_id, org_key)
    except VideosServiceError:
        ns.abort(502, "Videos service unavailable")
    if snap is None:
        ns.abort(404, "Linked video not found for organization")
    return snap


def _apply_snapshot_cache(item: PlaylistItem, snap: dict) -> None:
    item.cached_title = snap["title"]
    item.cached_youtube_video_id = snap.get("youtube_video_id")
    item.cached_duration_seconds = snap.get("duration_seconds")
    item.cached_status = snap["status"]


def make_namespace(record, *, path: str = "/playlists") -> Namespace:
    ns = Namespace(path.strip("/"), description="Playlist management")

    models = register_models(ns)
    playlist_model = models["playlist"]
    playlist_create = models["playlist_create"]
    playlist_update = models["playlist_update"]
    playlist_item_model = models["playlist_item"]
    item_add = models["item_add"]
    item_update = models["item_update"]
    reorder_model = models["reorder"]

    @ns.route("/")
    class PlaylistList(Resource):
        @ns.marshal_list_with(playlist_model)
        @ns.doc(params={
            "status": "Filter by status",
            "visibility": "Filter by visibility",
            "q": "Search title",
        })
        def get(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)

            q = Playlist.query.filter_by(organization_id=org.id)

            status = request.args.get("status")
            if status:
                if status not in _PLAYLIST_STATUSES:
                    ns.abort(400, f"Invalid status '{status}'")
                q = q.filter(Playlist.status == status)

            visibility = request.args.get("visibility")
            if visibility:
                if visibility not in _PLAYLIST_VISIBILITIES:
                    ns.abort(400, f"Invalid visibility '{visibility}'")
                q = q.filter(Playlist.visibility == visibility)

            search = request.args.get("q", "").strip()
            if search:
                q = q.filter(Playlist.title.ilike(f"%{search}%"))

            return q.order_by(Playlist.created_at.desc()).all()

        @ns.expect(playlist_create)
        @ns.marshal_with(playlist_model, code=201)
        def post(self):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)

            data = request.get_json() or {}
            title = (data.get("title") or "").strip()
            if not title:
                ns.abort(400, "title is required")

            status = data.get("status", "planning")
            if status not in _PLAYLIST_STATUSES:
                ns.abort(400, f"Invalid status '{status}'")
            visibility = data.get("visibility", "public")
            if visibility not in _PLAYLIST_VISIBILITIES:
                ns.abort(400, f"Invalid visibility '{visibility}'")

            slug = _unique_slug(title, org.id)
            playlist = Playlist(
                organization_id=org.id,
                title=title,
                slug=slug,
                description=data.get("description"),
                status=status,
                visibility=visibility,
                youtube_playlist_id=data.get("youtube_playlist_id"),
                relative_path=data.get("relative_path"),
                extra=data.get("extra", {}),
            )
            db.session.add(playlist)
            db.session.flush()

            record(
                organization=org_key,
                entity_type="playlist",
                entity_id=str(playlist.id),
                action="created",
                after=_snapshot(playlist),
            )
            db.session.commit()
            return playlist, 201

    @ns.route("/<int:playlist_id>")
    @ns.response(404, "Playlist not found")
    class PlaylistDetail(Resource):
        @ns.marshal_with(playlist_model)
        def get(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")
            return playlist

        @ns.expect(playlist_update)
        @ns.marshal_with(playlist_model)
        def put(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            data = request.get_json() or {}
            before = _snapshot(playlist)

            if "status" in data and data["status"] not in _PLAYLIST_STATUSES:
                ns.abort(400, f"Invalid status '{data['status']}'")
            if "visibility" in data and data["visibility"] not in _PLAYLIST_VISIBILITIES:
                ns.abort(400, f"Invalid visibility '{data['visibility']}'")

            updatable = ("title", "description", "status", "visibility",
                         "youtube_playlist_id", "relative_path", "extra")
            for key in updatable:
                if key in data:
                    setattr(playlist, key, data[key])

            if "title" in data and data["title"] != before["title"]:
                playlist.slug = _unique_slug(data["title"], org.id, exclude_id=playlist_id)

            record(
                organization=org_key,
                entity_type="playlist",
                entity_id=str(playlist_id),
                action="updated",
                before=before,
                after=_snapshot(playlist),
            )
            db.session.commit()
            return playlist

        @ns.response(204, "Deleted")
        def delete(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")
            if playlist.status == "published":
                ns.abort(409, "Cannot delete a published playlist; archive it first")

            before = _snapshot(playlist)
            db.session.delete(playlist)
            record(
                organization=org_key,
                entity_type="playlist",
                entity_id=str(playlist_id),
                action="deleted",
                before=before,
            )
            db.session.commit()
            return "", 204

    @ns.route("/<int:playlist_id>/archive")
    @ns.response(404, "Playlist not found")
    class PlaylistArchive(Resource):
        @ns.marshal_with(playlist_model)
        def post(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            before = _snapshot(playlist)
            playlist.status = "archived"
            record(
                organization=org_key,
                entity_type="playlist",
                entity_id=str(playlist_id),
                action="archived",
                before=before,
                after=_snapshot(playlist),
            )
            db.session.commit()
            return playlist

    # ------------------------------------------------------------------
    # Items sub-resource
    # ------------------------------------------------------------------

    @ns.route("/<int:playlist_id>/items")
    @ns.response(404, "Playlist not found")
    class PlaylistItemList(Resource):
        @ns.marshal_list_with(playlist_item_model)
        def get(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")
            return PlaylistItem.query.filter_by(playlist_id=playlist_id).order_by(
                PlaylistItem.position
            ).all()

        @ns.expect(item_add)
        @ns.marshal_with(playlist_item_model, code=201)
        def post(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            data = request.get_json() or {}
            video_ref_id = data.get("video_ref_id")
            title = (data.get("title") or "").strip()

            if not video_ref_id and not title:
                ns.abort(400, "Either video_ref_id (linked) or title (placeholder) is required")

            snap = None
            if video_ref_id:
                snap = _validate_video_ref_or_abort(ns, int(video_ref_id), org_key)

            # Next position = max existing + 1
            max_pos = db.session.execute(
                db.select(db.func.max(PlaylistItem.position)).filter_by(playlist_id=playlist_id)
            ).scalar() or 0

            item = PlaylistItem(
                playlist_id=playlist_id,
                position=max_pos + 1,
                video_ref_id=video_ref_id,
                cached_title=snap["title"] if snap else title,
                notes=data.get("notes"),
            )
            if snap:
                _apply_snapshot_cache(item, snap)
            db.session.add(item)
            db.session.flush()

            record(
                organization=org_key,
                entity_type="playlist_item",
                entity_id=str(item.id),
                action="added",
                after={
                    "playlist_id": playlist_id,
                    "position": item.position,
                    "video_ref_id": video_ref_id,
                },
            )
            db.session.commit()
            return item, 201

    @ns.route("/<int:playlist_id>/items/<int:item_id>")
    @ns.response(404, "Item not found")
    class PlaylistItemDetail(Resource):
        @ns.expect(item_update)
        @ns.marshal_with(playlist_item_model)
        def put(self, playlist_id: int, item_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            item = db.session.get(PlaylistItem, item_id)
            if not item or item.playlist_id != playlist_id:
                ns.abort(404, "Item not found")

            data = request.get_json() or {}
            before = {
                "video_ref_id": item.video_ref_id,
                "cached_title": item.cached_title,
                "notes": item.notes,
            }
            if "video_ref_id" in data:
                video_ref_id = data["video_ref_id"]
                if video_ref_id is None:
                    item.video_ref_id = None
                    item.cached_youtube_video_id = None
                    item.cached_duration_seconds = None
                    item.cached_status = None
                else:
                    snap = _validate_video_ref_or_abort(ns, int(video_ref_id), org_key)
                    item.video_ref_id = video_ref_id
                    _apply_snapshot_cache(item, snap)
            if "title" in data:
                item.cached_title = data["title"]
            if "notes" in data:
                item.notes = data["notes"]

            record(
                organization=org_key,
                entity_type="playlist_item",
                entity_id=str(item_id),
                action="updated",
                before=before,
                after={
                    "video_ref_id": item.video_ref_id,
                    "cached_title": item.cached_title,
                    "notes": item.notes,
                },
            )
            db.session.commit()
            return item

        @ns.response(204, "Removed")
        def delete(self, playlist_id: int, item_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            item = db.session.get(PlaylistItem, item_id)
            if not item or item.playlist_id != playlist_id:
                ns.abort(404, "Item not found")

            pos = item.position
            db.session.delete(item)
            db.session.flush()

            # Compact positions of subsequent items
            PlaylistItem.query.filter(
                PlaylistItem.playlist_id == playlist_id,
                PlaylistItem.position > pos,
            ).update({PlaylistItem.position: PlaylistItem.position - 1})

            record(
                organization=org_key,
                entity_type="playlist_item",
                entity_id=str(item_id),
                action="removed",
                before={"playlist_id": playlist_id, "position": pos},
            )
            db.session.commit()
            return "", 204

    @ns.route("/<int:playlist_id>/items/order")
    @ns.response(404, "Playlist not found")
    class PlaylistItemOrder(Resource):
        @ns.expect(reorder_model)
        def put(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            data = request.get_json() or {}
            ids = data.get("ids") or []
            if not isinstance(ids, list) or not ids:
                ns.abort(400, "'ids' must be a non-empty list")

            # Verify all IDs belong to this playlist
            items = {
                i.id: i
                for i in PlaylistItem.query.filter_by(playlist_id=playlist_id).all()
            }
            if set(ids) != set(items.keys()):
                ns.abort(400, "ids must contain exactly the playlist's current item IDs")

            # Capture before-order (sorted by current position)
            before_order = [i.id for i in sorted(items.values(), key=lambda x: x.position)]

            # Two-phase update so SQLite's immediate unique check doesn't fire:
            # phase 1 — move to temporary positions well outside [1..n]
            offset = len(ids) + 1000
            for i, item_id in enumerate(ids, start=offset):
                items[item_id].position = i
            db.session.flush()
            # phase 2 — assign final positions
            for pos, item_id in enumerate(ids, start=1):
                items[item_id].position = pos

            record(
                organization=org_key,
                entity_type="playlist",
                entity_id=str(playlist_id),
                action="reordered_items",
                before={"order": before_order},
                after={"order": ids},
            )
            db.session.commit()
            return {"reordered": len(ids)}, 200

    # ------------------------------------------------------------------
    # Refresh items — re-pull snapshots from studio-videos
    # ------------------------------------------------------------------

    @ns.route("/<int:playlist_id>/refresh-items")
    @ns.response(404, "Playlist not found")
    class PlaylistRefreshItems(Resource):
        def post(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")

            items = PlaylistItem.query.filter_by(playlist_id=playlist_id).all()
            linked_ids = [i.video_ref_id for i in items if i.video_ref_id]

            try:
                snapshots = bulk_snapshots(linked_ids, org_key)
            except VideosServiceError:
                ns.abort(502, "Videos service unavailable")
            now = datetime.now(UTC)
            report = []
            for item in items:
                if not item.video_ref_id:
                    report.append({"item_id": item.id, "status": "placeholder"})
                    continue
                snap = snapshots.get(item.video_ref_id)
                if snap is None:
                    report.append({"item_id": item.id, "status": "missing",
                                   "video_ref_id": item.video_ref_id})
                    continue
                _apply_snapshot_cache(item, snap)
                item.cache_refreshed_at = now
                report.append({"item_id": item.id, "status": "refreshed",
                               "video_ref_id": item.video_ref_id})

            db.session.commit()
            return {"refreshed": len([r for r in report if r["status"] == "refreshed"]),
                    "items": report}

    # ------------------------------------------------------------------
    # Export / Import
    # ------------------------------------------------------------------

    @ns.route("/<int:playlist_id>/export")
    @ns.response(404, "Playlist not found")
    class PlaylistExport(Resource):
        def get(self, playlist_id: int):
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)
            playlist = db.session.get(Playlist, playlist_id)
            if not playlist or playlist.organization_id != org.id:
                ns.abort(404, "Playlist not found")
            items = PlaylistItem.query.filter_by(
                playlist_id=playlist_id
            ).order_by(PlaylistItem.position).all()
            return {
                "title": playlist.title,
                "slug": playlist.slug,
                "description": playlist.description,
                "status": playlist.status,
                "visibility": playlist.visibility,
                "youtube_playlist_id": playlist.youtube_playlist_id,
                "relative_path": playlist.relative_path,
                "extra": playlist.extra,
                "items": [
                    {
                        "position": i.position,
                        "video_ref_id": i.video_ref_id,
                        "cached_title": i.cached_title,
                        "notes": i.notes,
                    }
                    for i in items
                ],
            }

    @ns.route("/import")
    class PlaylistImport(Resource):
        def post(self):
            """Idempotent import — upserts on org+slug.

            WARNING: When updating an existing playlist with ``items`` present,
            existing items are fully replaced (deleted and recreated with new IDs).
            Omit ``items`` to leave existing items intact.
            """
            org_key = request_organization()
            org = _get_org_or_abort(ns, org_key)

            data = request.get_json()
            if not isinstance(data, list):
                ns.abort(400, "Expected a JSON array of playlist objects")

            results = []
            for entry in data:
                title = (entry.get("title") or "").strip()
                if not title:
                    ns.abort(400, "Each entry requires a 'title'")

                status = entry.get("status")
                if status and status not in _PLAYLIST_STATUSES:
                    ns.abort(400, f"Invalid status '{status}' for '{title}'")
                visibility = entry.get("visibility")
                if visibility and visibility not in _PLAYLIST_VISIBILITIES:
                    ns.abort(400, f"Invalid visibility '{visibility}' for '{title}'")

                slug = entry.get("slug") or _slugify(title)
                existing = Playlist.query.filter_by(
                    organization_id=org.id, slug=slug
                ).first()

                if existing:
                    for key in ("title", "description", "status", "visibility",
                                "youtube_playlist_id", "relative_path", "extra"):
                        if key in entry:
                            setattr(existing, key, entry[key])
                    db.session.flush()
                    if "items" in entry:
                        PlaylistItem.query.filter_by(playlist_id=existing.id).delete()
                        for pos, item_data in enumerate(entry.get("items") or [], start=1):
                            cached_title = (
                                item_data.get("cached_title")
                                or f"Video #{item_data.get('video_ref_id')}"
                            )
                            item_pos = item_data.get("position")
                            db.session.add(PlaylistItem(
                                playlist_id=existing.id,
                                position=item_pos if item_pos is not None else pos,
                                video_ref_id=item_data.get("video_ref_id"),
                                cached_title=cached_title,
                                notes=item_data.get("notes"),
                            ))
                    results.append({"id": existing.id, "slug": slug, "action": "updated"})
                else:
                    playlist = Playlist(
                        organization_id=org.id,
                        title=title,
                        slug=slug,
                        description=entry.get("description"),
                        status=entry.get("status", "planning"),
                        visibility=entry.get("visibility", "public"),
                        youtube_playlist_id=entry.get("youtube_playlist_id"),
                        relative_path=entry.get("relative_path"),
                        extra=entry.get("extra", {}),
                    )
                    db.session.add(playlist)
                    db.session.flush()

                    for pos, item_data in enumerate(entry.get("items") or [], start=1):
                        cached_title = (
                            item_data.get("cached_title")
                            or f"Video #{item_data.get('video_ref_id')}"
                        )
                        item_pos = item_data.get("position")
                        item = PlaylistItem(
                            playlist_id=playlist.id,
                            position=item_pos if item_pos is not None else pos,
                            video_ref_id=item_data.get("video_ref_id"),
                            cached_title=cached_title,
                            notes=item_data.get("notes"),
                        )
                        db.session.add(item)

                    results.append({"id": playlist.id, "slug": slug, "action": "created"})

            db.session.commit()
            return results

    return ns
