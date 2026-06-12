# Build context: studio/ (parent directory)
FROM python:3.14-slim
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
CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync gunicorn -b 0.0.0.0:5002 'app:create_app()'"]
