# Togetherly

Togetherly is a privacy-first, self-hosted web app for partners to manage shared expenses. The initial release provides a bilingual shell and a server health check. Authentication, imports, financial calculations and database tables are still planned.

## Repository

- `backend/` contains the Python 3.12 FastAPI package, Pydantic response types and pytest tests. SQLAlchemy, SQLite and Alembic are the planned persistence stack.
- `frontend/` contains React, strict TypeScript, Vite, react-i18next and Vitest. Recharts is installed for future charts.
- `docs/` contains the [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).
- `docker/` contains the Dockerfile, its build context exclusions and the Compose configuration.
- `.github/workflows/` validates both applications and the Docker deployment.

## Development

Install uv and Node.js 24 with npm. From the repository root, start the API in one terminal.

```sh
cd backend
uv sync --locked
uv run uvicorn togetherly.main:app --reload
```

Start the UI in another terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open [the development UI](http://127.0.0.1:5173). Vite proxies /api to 127.0.0.1 on port 8000. German browser locales use Austrian German. Other locales default to English. A manual selection is saved in browser storage when available.

Run checks from the repository root after installing dependencies.

```sh
(cd backend && uv run ruff format --check && uv run ruff check && uv run pytest)
(cd frontend && npm run format && npm run lint && npm test && npm run build)
```

## Docker Compose

Run these commands from the repository root.

```sh
docker compose -f docker/docker-compose.yml up --build --wait
curl -fsS http://127.0.0.1:8080/api/health
docker compose -f docker/docker-compose.yml down
```

Open [Togetherly](http://127.0.0.1:8080) before the final command. The named volume `togetherly-data` persists at `/data` across container replacement. Removing the volume destroys its contents. No database is created yet.

Set `HOST_PORT` (8080), `TZ` (Europe/Vienna) or `DATABASE_PATH` (/data/togetherly.sqlite3) in the shell or an untracked root .env file. Keep the database inside /data for persistence. Outside Docker the default path is data/togetherly.sqlite3 relative to the backend working directory.

## Privacy

Dependency installation and image builds require network access. The running app uses local assets and same-origin requests with no external services or telemetry. Keep real exports, credentials, backups and private data outside the repository. Never enter banking credentials.

Keep the loopback binding until authentication and TLS are implemented. For future LAN access, retain the loopback port and put a local HTTPS reverse proxy in front of it. Bind the proxy to the private interface and restrict its firewall rules to trusted clients.
