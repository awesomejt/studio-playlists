"""Convert all timestamp columns to TIMESTAMPTZ (Postgres only).

Revision ID: 0004
Revises: 0003
Create Date: 2026-06-14
"""

from __future__ import annotations

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_COLS = [
    ("organizations", "created_at"),
    ("organizations", "updated_at"),
    ("audit_events", "created_at"),
    ("settings", "updated_at"),
    ("todos", "created_at"),
    ("todos", "updated_at"),
    ("integration_connections", "created_at"),
    ("integration_connections", "updated_at"),
    ("integration_mappings", "created_at"),
    ("integration_mappings", "updated_at"),
    ("integration_mappings", "last_synced_at"),
    ("integration_mappings", "last_local_version"),
    ("integration_mappings", "last_remote_version"),
    ("integration_sync_state", "created_at"),
    ("integration_sync_state", "updated_at"),
    ("integration_sync_state", "last_pull_at"),
    ("integration_sync_state", "last_push_at"),
    ("playlists", "created_at"),
    ("playlists", "updated_at"),
    ("playlist_items", "created_at"),
    ("playlist_items", "updated_at"),
    ("playlist_items", "cache_refreshed_at"),
]


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table, col in _COLS:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {col} TYPE TIMESTAMP WITH TIME ZONE "
            f"USING {col} AT TIME ZONE 'UTC'"
        )


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table, col in reversed(_COLS):
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {col} TYPE TIMESTAMP WITHOUT TIME ZONE "
            f"USING {col} AT TIME ZONE 'UTC'"
        )
