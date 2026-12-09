# studio-playlists — TODO

## Phase 0 — Bootstrap
- [x] Scaffold repo: pyproject (uv), Dockerfile, compose (api :5002, pg :5434, test profile), ruff, .gitignore
- [x] GitHub Actions CI (lint + test + openapi drift)
- [x] Wire `studio-core` (local path pin); app factory + healthz/metrics/logging
- [x] Alembic 0001: organizations, playlists, playlist_items, enums
- [x] studio_core factories: todos, audit, settings, integration_* (0002)

## Phase 1 — Core API
- [x] Playlists CRUD + archive + filters + slug generation, org scoping, audit, tests
- [x] Items: add linked/placeholder, edit, remove, link-placeholder flow
- [x] Atomic reorder endpoint (`PUT /playlists/{id}/items/order`) + dense-position invariant tests
- [x] Derived totals in playlist read (count, duration sum, unpublished-linked count)

## Phase 2 — Interop
- [x] `videos_client.py` + `POST /playlists/{id}/refresh-items` with per-item report
- [x] Vendor snapshot contract fixtures from studio-videos; contract test in CI
- [x] Org-match validation on link/refresh
- [x] Export / idempotent import
- [x] integration-tests container (videos API stubbed)

## Phase 3 — Todoist
- [x] Mount studio_core todoist routes + scheduler; playlist → project, todos → tasks
- [x] Manual connect/sync/reconcile verified against test account

## Phase 4 — Production & beyond
- [x] App-owned k8s base (Deployment + Service, `/healthz` probes, deploy-owned secrets)
- [x] Register k8s base in studio-deploy test/prod overlays — vendored at studio-playlists-v0.1.0 (see studio-deploy k8s/apps/)
- [x] Image build/publish workflow: .github/workflows/release.yaml; triggers on studio-playlists-v* tags; pushes ghcr.io/awesomejt/studio-playlists:{version}
- [x] Migration support: `extra.migrated_from_id` on import (refactor MIGRATION-PLAN.md)
- [ ] YouTube Data API playlist sync (stretch — push order/membership to YouTube)

## Review follow-ups (2026-06-12, see ../REPORT.md)
- [x] Validate status/visibility on create + import (was DB-level 500); PUT validates before mutation
- [x] videos_client: raise VideosServiceError on transport errors; routes return 502; 404 only for missing videos (2026-06-12)
- [x] migration 0003: unique constraint on integration_mappings (2026-06-12)
- [x] deleted empty app/config.py (2026-06-12)
- [x] Audit records for item update + reorder (2026-06-14)
- [x] Import: document or implement nested-items reconciliation for existing playlists (2026-06-14)
- [x] Commit openapi.json + drift test (videos has the pattern) (done — tests/test_openapi.py + committed spec exist)

## Review follow-ups (2026-07-12, see ../REPORT.md)
- [ ] Import create path: `item_data["position"]` raises KeyError → 500 when an item omits position; update path renumbers via enumerate — make both paths tolerate missing positions consistently (routes_playlists.py ~line 627)
- [ ] Document loudly in /import Swagger description: updating an existing playlist with `items` present is full replacement (delete + recreate, new item IDs) — interacts badly with any future item-level Todoist mappings
- [ ] Pagination on GET /playlists/ (limit/offset + X-Total-Count)
- [ ] Adopt shared unique_slug helper from studio-core once it exists (Q2)
- [ ] Consider `target_publish_at` + calendar support (REPORT.md §3.2) — coordinate with videos/courses
