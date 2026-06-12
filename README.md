# studio-playlists

API and database for managing **YouTube playlists**: playlist identity, ordered
membership, publishing state, todos, and Todoist sync.

Part of the Creator Studio family. Playlists **reference** videos owned by
[studio-videos](../studio-videos/) via `video_ref_id` plus a cached display snapshot —
no shared database, and the app keeps working when studio-videos is unreachable.

| | |
|---|---|
| Status | planned — built second, after studio-videos (introduces the cross-app reference pattern) |
| Stack | Python 3.14, Flask + flask-restx, SQLAlchemy, Alembic, UV, pytest, Postgres 18 |
| API port | 5002 (dev) |
| Depends on | [studio-shared](../studio-shared/) → `studio-core`; studio-videos **read API only** |
| Consumed by | studio-cli, studio-web |

## Documents

* [REQUIREMENTS.md](REQUIREMENTS.md) — what it must do
* [TECH-SPEC.md](TECH-SPEC.md) — schema, API surface, layout, testing
* [AGENTS.md](AGENTS.md) — workflow instructions for coding agents
* [TODO.md](TODO.md) — phased backlog
* [MEMORY.md](MEMORY.md) — seeded decisions and context
* [project.yaml](project.yaml) — machine-readable project metadata

## Deployment

`k8s/base` contains the app-owned Kubernetes base consumed by `studio-deploy`. The base
expects deploy-owned secrets named `studio-app-secrets` with `PLAYLISTS_DATABASE_URL`,
`PLAYLISTS_TODOIST_TEST_API_TOKEN`, and `PLAYLISTS_TODOIST_PROD_API_TOKEN`. It also sets
`VIDEOS_API_URL` to the in-cluster `studio-videos` Service.

Validate the base with:

```bash
kubectl kustomize k8s/base
```

## Origin

Extracted from the `course-management` monorepo, where playlists were `content_items`
rows with videos as generic children. Here membership is an explicit, ordered
`playlist_items` table with snapshot caching and placeholder support.
