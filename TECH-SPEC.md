# studio-playlists — Technical Specification

## Stack

Python 3.14 · Flask + flask-restx · SQLAlchemy 2.x · Alembic · UV · pytest · PostgreSQL 18.
Shared subsystems from `studio-core` (git-tag pinned). Outbound HTTP to studio-videos via
a thin `videos_client.py` (requests, short timeout, never on the critical read path).

## Repository layout

```
studio-playlists/
  app/
    __init__.py          # app factory + studio_core blueprints
    models.py            # Organization, Playlist, PlaylistItem (+ core mixins)
    routes_playlists.py
    routes_items.py      # add/remove/reorder/refresh
    videos_client.py     # snapshot lookups against studio-videos (VIDEOS_API_URL)
    contracts.py
    config.py
  migrations/  tests/  integration-tests/
  compose.yaml           # api :5002 + postgres :5434 + test profile
  k8s/base/              # app-owned Kubernetes base, composed by studio-deploy
  pyproject.toml  openapi.json
```

## Database schema

```sql
CREATE TABLE organizations (              -- same shape as studio-videos; slug-consistent
    id SERIAL PRIMARY KEY,
    key VARCHAR(100) NOT NULL UNIQUE,
    display_name VARCHAR(255) NOT NULL,
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE playlist_status AS ENUM
    ('planning','assembling','publishing','published','archived');
CREATE TYPE playlist_visibility AS ENUM ('public','unlisted','private');

CREATE TABLE playlists (
    id                  SERIAL PRIMARY KEY,
    organization_id     INTEGER NOT NULL REFERENCES organizations(id),
    title               VARCHAR(255) NOT NULL,
    slug                VARCHAR(255) NOT NULL,
    description         TEXT,
    status              playlist_status NOT NULL DEFAULT 'planning',
    visibility          playlist_visibility NOT NULL DEFAULT 'public',
    youtube_playlist_id VARCHAR(50),
    relative_path       TEXT,                -- e.g. playlists/<slug>
    extra               JSONB NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, slug)
);

CREATE TABLE playlist_items (
    id                       SERIAL PRIMARY KEY,
    playlist_id              INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    position                 INTEGER NOT NULL,
    video_ref_id             INTEGER,          -- id in studio-videos; NULL = placeholder
    cached_title             VARCHAR(255) NOT NULL,
    cached_youtube_video_id  VARCHAR(20),
    cached_duration_seconds  INTEGER,
    cached_status            VARCHAR(50),      -- last-seen video status, display only
    cache_refreshed_at       TIMESTAMPTZ,
    notes                    TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (playlist_id, position) DEFERRABLE INITIALLY DEFERRED   -- allows atomic reorder
);
CREATE INDEX idx_playlist_items_video_ref ON playlist_items(video_ref_id);

-- todos / audit_events / settings / integration_* from studio_core factories
-- (todos FK target: playlists(id)).
```

Design notes:
* `video_ref_id` is **not** a Postgres FK (it crosses an app boundary). Integrity is
  contract-level: validated against the snapshot API at link/refresh time; dangling refs
  surface in refresh reports rather than blocking reads.
* Cached fields make every playlist read self-contained — zero cross-service calls on the
  hot path. `cache_refreshed_at` shows staleness in UIs.
* The deferrable unique on `(playlist_id, position)` lets reorder rewrite all positions in
  one transaction.

## API surface

| Method & path | Purpose |
|---|---|
| `GET/POST /playlists/` · `GET/PUT/DELETE /playlists/{id}` | CRUD (filters: status, visibility, q) |
| `POST /playlists/{id}/archive` | soft archive |
| `GET/POST /playlists/{id}/items` | list / add (linked via `video_ref_id`, or placeholder via `title`) |
| `PUT/DELETE /playlists/{id}/items/{item_id}` | edit (incl. linking a placeholder) / remove |
| `PUT /playlists/{id}/items/order` | atomic reorder — body: ordered list of item IDs |
| `POST /playlists/{id}/refresh-items` | re-pull snapshots; returns per-item report (refreshed / stale / missing / org-mismatch) |
| `GET /playlists/{id}/export` · `POST /playlists/import` | tree export / idempotent import |
| todos / audit / settings / todoist / healthz / metrics | studio_core, as in studio-videos |

## Interop contract (consumes studio-videos)

`videos_client.py` calls `POST {VIDEOS_API_URL}/videos/snapshots` with
`{"ids": [...], "organization": "<key>"}`; treats network errors as "stale, retry later".
Contract fixtures from the studio-videos repo are vendored into tests so drift fails CI.

## Testing & CI

Same pattern as studio-videos: pytest per route, compose `test` profile integration tests
(with a stubbed videos API container or responses-mocked client), ruff, openapi drift
check, image build.

## Kubernetes

The app-owned base is environment-neutral. `studio-deploy` owns namespaces, ingress,
Postgres, and secret generation, then references this base by immutable release tag. The
base exposes a ClusterIP Service on port 5002, uses `/healthz` readiness and liveness
probes, reads `DATABASE_URL` from `studio-app-secrets/PLAYLISTS_DATABASE_URL`, and sets
`VIDEOS_API_URL` to `http://studio-videos:5003`.

## Configuration (env)

`DATABASE_URL`, `VIDEOS_API_URL`, Todoist vars (same contract as studio-videos).
