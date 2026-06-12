# MEMORY — studio-playlists

Durable context for agents and future sessions. Append decisions with dates; read at
session start (per AGENTS.md).

## Identity

- Owns playlist identity, ordered membership, publishing state. Part of Creator Studio.
- Siblings: studio-videos (system of record for videos — we hold `video_ref_id` + cached
  snapshots), studio-courses (unrelated), studio-cli / studio-web (clients),
  studio-shared (`studio-core`), studio-deploy.
- Born 2026-06-11 from the `course-management` monorepo refactor (blueprint in that
  repo's `refactor/` folder).

## Decisions

- **2026-06-11 — Reference + cache, not shared DB.** Playlist items carry `video_ref_id`
  (no Postgres FK across apps) plus cached display fields. Reads never depend on
  studio-videos being reachable; refresh is explicit and reports staleness.
- **2026-06-11 — Placeholders are first-class.** A playlist can be drafted before its
  videos exist in studio-videos; linking later preserves position.
- **2026-06-11 — Deferrable unique `(playlist_id, position)`** so reorder is one atomic
  transaction with dense positions.
- **2026-06-11 — Typed schema over generic content table** (family-wide decision; see
  refactor RECOMMENDATIONS.md).
- **2026-06-11 — Shared behavior from studio-core only** (todos, audit, settings,
  Todoist, observability).

- **2026-06-12 — Create-time enum validation (suite review, see ../REPORT.md).**
  `POST /playlists/` and `/playlists/import` now validate `status`/`visibility` before
  insert (was a Postgres enum error → 500; now 400), and PUT validates before mutating.
  Known gaps recorded in REPORT.md: videos_client treats a down studio-videos as 404
  "not found" (should be 502), item update/reorder are not audited, import of an
  existing playlist ignores nested items.

## Operator context

- Solo developer (Jason): Flask advanced, Go comfortable, React novice. Container-first
  validation. Homelab k3s. Todoist local-first sync (push + scheduled pull, no public
  webhook).

## Implementation state

- **2026-06-11 — Phase 0 complete.** Scaffold, app factory (healthz/metrics/JSON logging),
  Alembic migrations 0001 (organizations/playlists/playlist_items + Postgres enums) and 0002
  (studio_core tables). 5 bootstrap tests pass; ruff clean.
  studio-core pinned by local path; switch to git tag when repos are pushed.
  PlaylistItem.video_ref_id is NOT a Postgres FK (cross-service reference); integrity is
  contract-level, validated at link/refresh time.
  Deferrable unique constraint on (playlist_id, position) enables atomic reorder in one txn.
- **2026-06-11 — Phase 1 complete.** 29 tests pass, ruff clean.
  Routes: GET/POST /playlists/, GET/PUT/DELETE /playlists/{id}, POST /{id}/archive,
  GET/POST /{id}/items, PUT/DELETE /{id}/items/{item_id}, PUT /{id}/items/order.
  Two-phase reorder (offset+1000 then final) for SQLite immediate-unique-check compatibility.
  Derived totals (item_count, total_duration_seconds, unpublished_linked_count) computed in-memory.

- **2026-06-12 — Phase 2 review cleanup.** Added generated `openapi.json` with a drift
  test; fixed migration lint formatting. Linked playlist items now validate
  `video_ref_id` through studio-videos using the current organization and seed local
  cache fields from the snapshot. Refresh tests assert the org header contract via
  `bulk_snapshots(..., organization)`. Import coverage proves `extra.migrated_from_id`
  is preserved. Offline suite: 44 tests pass; ruff clean.
- **2026-06-12 — Todoist live check passed.** Using the test token from the parent
  `.env` (legacy `TODO_API_DEV_TOKEN` fallback), verified status, connect, dry-run sync,
  live sync, dry-run reconcile, and remote task cleanup against Todoist API v1.
- **2026-06-12 — Compose integration-test path implemented.** Added an isolated compose
  test profile (`api-test`, `postgres-test`, `videos-stub`, `integration-tests`) and
  HTTP smoke coverage for health, playlist creation, placeholder items, linked items via
  stubbed studio-videos snapshots, refresh-items, item listing, and export. The API
  container now runs Alembic migrations before gunicorn; this exposed the same
  Postgres enum duplication risk seen in studio-courses, so migration `0001` now binds
  playlist enum columns to the pre-created types. Added Docker ignore files, `gunicorn`
  runtime dependency, and corrected the `VIDEOS_API_URL` default to studio-videos port
  `5003`. Verification: 44 offline tests pass, Ruff clean, compose integration profile
  2 tests pass.
- **2026-06-12 — App-owned Kubernetes base added.** `k8s/base` now defines the
  `studio-playlists` Deployment and ClusterIP Service for studio-deploy to compose by
  release tag. The Deployment uses the image location
  `ghcr.io/awesomejt/studio-playlists:0.1.0`, relies on the Dockerfile command to run
  Alembic before gunicorn, uses `/healthz` probes on port 5002, reads
  `PLAYLISTS_DATABASE_URL` and Todoist tokens from deploy-owned `studio-app-secrets`,
  and sets `VIDEOS_API_URL=http://studio-videos:5003`. Deploy overlay registration
  remains pending until a release tag exists to pin.
- **2026-06-12 — GitHub Actions CI added.** `.github/workflows/ci.yaml` checks out
  `studio-playlists` and sibling `awesomejt/studio-shared` so the current local path pin
  (`../studio-shared/python/studio-core`) resolves in CI. The job installs UV, runs
  `uv sync --frozen`, `uv run ruff check .`, and `uv run pytest -q`; pytest includes
  the committed `openapi.json` drift test. A separate image publish workflow is still
  needed before release-tag deploy refs can consume
  `ghcr.io/awesomejt/studio-playlists`.

## Gotchas / open questions

- Snapshot contract is pinned to a studio-videos version — bump fixtures and pin
  together, never separately.
- Local linked-video validation defaults to `http://localhost:5003`; compose/k8s should
  always set `VIDEOS_API_URL` explicitly when studio-videos is not on localhost.
- The k8s base is buildable on its own, but deploy overlays should not reference it from
  a floating branch. Add the remote kustomize ref only after `studio-playlists-v...` is
  tagged and pushed.
- Migration: old playlists' child videos become studio-videos records *first*, then items
  here referencing the new IDs (ID map produced by the migration script).
- YouTube Data API sync is deliberately deferred; don't let its absence leak `youtube_*`
  writes into odd places — those columns are manual-entry until that phase.
