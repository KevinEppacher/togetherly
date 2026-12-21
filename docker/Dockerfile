FROM node:24-alpine AS frontend
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
WORKDIR /app
COPY backend/ .
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim
WORKDIR /app
RUN groupadd --gid 10001 togetherly && useradd --uid 10001 --gid togetherly --no-create-home togetherly \
    && install -d -o togetherly -g togetherly /data
COPY --from=backend /app/.venv .venv
COPY --from=backend /app/alembic.ini ./
COPY --from=backend /app/migrations migrations
COPY --from=frontend /ui/dist static
ENV PATH="/app/.venv/bin:$PATH" STATIC_DIR=/app/static DATABASE_PATH=/data/togetherly.sqlite3 PYTHONDONTWRITEBYTECODE=1
USER togetherly
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=3)"]
CMD ["sh", "-ec", "alembic upgrade head && exec uvicorn togetherly.main:app --host 0.0.0.0 --port 8080 --no-access-log"]
