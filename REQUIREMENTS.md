# studio-playlists — Requirements

## Purpose

Manage YouTube playlists as first-class projects: define the collection, order it, track
assembly/publication, and keep a working link to the videos that fill it.

## Functional requirements

### Playlist management
- CRUD playlists: title, slug, description, visibility (public/unlisted/private),
  YouTube playlist ID, target publish notes, relative working path.
- Playlist lifecycle: `planning → assembling → publishing → published`, plus `archived`.
- List/filter by organization, status, visibility; search by title.

### Membership (playlist items)
- Ordered items within a playlist; positions are explicit and dense (1..n).
- Two item kinds:
  - **Linked** — `video_ref_id` points at a studio-videos record; display fields
    (`cached_title`, `cached_youtube_video_id`, `cached_duration_seconds`) are cached
    locally and refreshed on demand.
  - **Placeholder** — no `video_ref_id`; manual title for videos not (yet) tracked in
    studio-videos. Can be linked later without losing position.
- Add / remove / reorder items; reorder accepts a full ordered ID list (bulk) — the
  primary CLI/web operation.
- `POST /playlists/{id}/refresh-items` re-pulls snapshots from the studio-videos API;
  stale or unreachable lookups are reported, never fatal (cache + placeholders keep the
  playlist usable offline).
- Derived totals: item count, known duration sum, count of unpublished linked videos.

### Organization scoping
- Playlists and items are org-scoped; `video_ref_id` must reference a video in the same
  organization (validated at link/refresh time via the snapshot API).

### Todos / Audit / Settings
- Todo list per playlist; audit events for every mutation; org-scoped settings — all via
  `studio-core`.

### Import / export
- Tree export (playlist + items) as JSON; bulk import idempotent on
  `(organization, slug)`, items matched by position.

### Todoist integration
- Playlist → Todoist project, playlist todos → tasks; local-first push + scheduled pull
  (studio-core engine).

## Non-functional
- `/healthz`, `/metrics`, JSON stdout logs; Alembic from day one; pytest + compose
  integration tests; Swagger + committed `openapi.json`.

## Out of scope
- Video production tracking (studio-videos owns it; we only cache display snapshots).
- Actual YouTube playlist sync via YouTube Data API (future phase; schema reserves
  `youtube_playlist_id` and per-item `cached_youtube_video_id`).
- Course/chapter concepts.
