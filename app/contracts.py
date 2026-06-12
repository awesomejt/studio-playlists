"""Flask-restx model definitions for studio-playlists."""

from __future__ import annotations

from flask_restx import fields


def register_models(ns):
    """Register API models on a Namespace and return them keyed by short name."""

    playlist_item_model = ns.model(
        "PlaylistItem",
        {
            "id": fields.Integer(readonly=True),
            "playlist_id": fields.Integer(readonly=True),
            "position": fields.Integer,
            "video_ref_id": fields.Integer,
            "cached_title": fields.String,
            "cached_youtube_video_id": fields.String,
            "cached_duration_seconds": fields.Integer,
            "cached_status": fields.String,
            "cache_refreshed_at": fields.DateTime,
            "notes": fields.String,
            "created_at": fields.DateTime(readonly=True),
            "updated_at": fields.DateTime(readonly=True),
        },
    )

    playlist_model = ns.model(
        "Playlist",
        {
            "id": fields.Integer(readonly=True),
            "organization_id": fields.Integer(readonly=True),
            "title": fields.String(required=True),
            "slug": fields.String(readonly=True),
            "description": fields.String,
            "status": fields.String,
            "visibility": fields.String,
            "youtube_playlist_id": fields.String,
            "relative_path": fields.String,
            "extra": fields.Raw,
            "items": fields.List(fields.Nested(playlist_item_model), readonly=True),
            "created_at": fields.DateTime(readonly=True),
            "updated_at": fields.DateTime(readonly=True),
        },
    )

    playlist_create_model = ns.model(
        "PlaylistCreate",
        {
            "title": fields.String(required=True),
            "description": fields.String,
            "status": fields.String,
            "visibility": fields.String,
            "youtube_playlist_id": fields.String,
            "relative_path": fields.String,
            "extra": fields.Raw,
        },
    )

    playlist_update_model = ns.model(
        "PlaylistUpdate",
        {
            "title": fields.String,
            "description": fields.String,
            "status": fields.String,
            "visibility": fields.String,
            "youtube_playlist_id": fields.String,
            "relative_path": fields.String,
            "extra": fields.Raw,
        },
    )

    item_add_model = ns.model(
        "PlaylistItemAdd",
        {
            "video_ref_id": fields.Integer(description="Link by ID; omit for placeholder"),
            "title": fields.String(description="Title (required for placeholders)"),
            "notes": fields.String,
        },
    )

    item_update_model = ns.model(
        "PlaylistItemUpdate",
        {
            "video_ref_id": fields.Integer(description="Link a placeholder to a video"),
            "title": fields.String,
            "notes": fields.String,
        },
    )

    reorder_model = ns.model(
        "PlaylistItemOrder",
        {
            "ids": fields.List(fields.Integer, required=True, description="Ordered item IDs"),
        },
    )

    return {
        "playlist": playlist_model,
        "playlist_create": playlist_create_model,
        "playlist_update": playlist_update_model,
        "playlist_item": playlist_item_model,
        "item_add": item_add_model,
        "item_update": item_update_model,
        "reorder": reorder_model,
    }
