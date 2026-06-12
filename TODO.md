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
- [ ] videos_client: distinguish videos-service-down (502) from video-not-found (404); do not mark items "missing" on transport errors in refresh-items
- [ ] Audit records for item update + reorder (add/remove are audited; update/reorder are not)
- [ ] Import: document or implement nested-items reconciliation for existing playlists
- [ ] Remove or populate empty app/config.py (courses has the real pattern)
- [ ] Commit openapi.json + drift test (videos has the pattern)
