# Build context: studio/ (parent directory)
FROM python:3.15-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /workspace
COPY studio-shared/python/studio-core/ ./studio-shared/python/studio-core/
COPY studio-playlists/pyproject.toml studio-playlists/uv.lock ./studio-playlists/

WORKDIR /workspace/studio-playlists
RUN uv sync --frozen --no-dev

COPY studio-playlists/app/ ./app/
COPY studio-playlists/migrations/ ./migrations/
COPY studio-playlists/alembic.ini ./

EXPOSE 5002
# -w 1: the Todoist background reconcile scheduler starts one thread per
# gunicorn worker; keep workers=1 so only one reconcile loop runs per pod.
# Scale via replicas (with TODOIST_RECONCILE_ENABLED=true on exactly one).
CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync gunicorn -w 1 -b 0.0.0.0:5002 'app:create_app()'"]
