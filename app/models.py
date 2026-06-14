"""Domain models for studio-playlists."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# ------------------------------------------------------------------
# Organization
# ------------------------------------------------------------------


class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False, unique=True)
    display_name = db.Column(db.String(255), nullable=False)
    settings = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    playlists = db.relationship("Playlist", back_populates="organization", lazy="dynamic")


# ------------------------------------------------------------------
# Playlist
# ------------------------------------------------------------------

_playlist_status = sa.Enum(
    "planning", "assembling", "publishing", "published", "archived",
    name="playlist_status",
    create_type=False,
)

_playlist_visibility = sa.Enum(
    "public", "unlisted", "private",
    name="playlist_visibility",
    create_type=False,
)


class Playlist(db.Model):
    __tablename__ = "playlists"

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id"), nullable=False, index=True
    )
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(_playlist_status, nullable=False, default="planning")
    visibility = db.Column(_playlist_visibility, nullable=False, default="public")
    youtube_playlist_id = db.Column(db.String(50))
    relative_path = db.Column(db.Text)
    extra = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    organization = db.relationship("Organization", back_populates="playlists")
    items = db.relationship(
        "PlaylistItem",
        back_populates="playlist",
        cascade="all, delete-orphan",
        order_by="PlaylistItem.position",
    )

    __table_args__ = (
        sa.UniqueConstraint("organization_id", "slug", name="uq_playlists_org_slug"),
    )


# ------------------------------------------------------------------
# PlaylistItem
# ------------------------------------------------------------------


class PlaylistItem(db.Model):
    __tablename__ = "playlist_items"

    id = db.Column(db.Integer, primary_key=True)
    playlist_id = db.Column(
        db.Integer, db.ForeignKey("playlists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False)
    # Not a Postgres FK — cross-service reference; NULL = placeholder.
    video_ref_id = db.Column(db.Integer, index=True)
    cached_title = db.Column(db.String(255), nullable=False)
    cached_youtube_video_id = db.Column(db.String(20))
    cached_duration_seconds = db.Column(db.Integer)
    cached_status = db.Column(db.String(50))
    cache_refreshed_at = db.Column(db.DateTime(timezone=True))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    playlist = db.relationship("Playlist", back_populates="items")

    __table_args__ = (
        sa.UniqueConstraint("playlist_id", "position", name="uq_playlist_items_position"),
    )
