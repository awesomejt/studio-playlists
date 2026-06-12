"""Initial schema: organizations, playlists, playlist_items.

Revision ID: 0001
Revises:
Create Date: 2026-06-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Postgres enum types
    op.execute(
        "CREATE TYPE playlist_status AS ENUM "
        "('planning','assembling','publishing','published','archived')"
    )
    op.execute("CREATE TYPE playlist_visibility AS ENUM ('public','unlisted','private')")

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("settings", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "playlists",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer,
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column(
            "status",
            postgresql.ENUM(
                "planning",
                "assembling",
                "publishing",
                "published",
                "archived",
                name="playlist_status",
                create_type=False,
            ),
            nullable=False,
            server_default="planning",
        ),
        sa.Column(
            "visibility",
            postgresql.ENUM(
                "public",
                "unlisted",
                "private",
                name="playlist_visibility",
                create_type=False,
            ),
            nullable=False,
            server_default="public",
        ),
        sa.Column("youtube_playlist_id", sa.String(50)),
        sa.Column("relative_path", sa.Text),
        sa.Column("extra", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "slug", name="uq_playlists_org_slug"),
    )
    op.create_index("idx_playlists_org", "playlists", ["organization_id"])

    op.create_table(
        "playlist_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "playlist_id",
            sa.Integer,
            sa.ForeignKey("playlists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("video_ref_id", sa.Integer),
        sa.Column("cached_title", sa.String(255), nullable=False),
        sa.Column("cached_youtube_video_id", sa.String(20)),
        sa.Column("cached_duration_seconds", sa.Integer),
        sa.Column("cached_status", sa.String(50)),
        sa.Column("cache_refreshed_at", sa.DateTime(timezone=True)),
        sa.Column("notes", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "playlist_id",
            "position",
            name="uq_playlist_items_position",
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    op.create_index("idx_playlist_items_playlist", "playlist_items", ["playlist_id"])
    op.create_index("idx_playlist_items_video_ref", "playlist_items", ["video_ref_id"])

    # Seed default organization
    op.execute(
        "INSERT INTO organizations (key, display_name) VALUES ('default', 'Default') "
        "ON CONFLICT (key) DO NOTHING"
    )


def downgrade() -> None:
    op.drop_table("playlist_items")
    op.drop_table("playlists")
    op.drop_table("organizations")
    op.execute("DROP TYPE IF EXISTS playlist_visibility")
    op.execute("DROP TYPE IF EXISTS playlist_status")
