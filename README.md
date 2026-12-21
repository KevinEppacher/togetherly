# Togetherly

Togetherly is a privacy-first, self-hosted web app for partners to manage shared expenses. The bilingual shell displays server health. The backend now provides an independently tested financial domain and SQLite storage. The Python service imports George and Raiffeisen Mein ELBA CSVs. Authentication, upload endpoints, import screens and financial calculations are still planned.

## Repository

- `backend/` contains the Python 3.12 FastAPI package, Pydantic response types and pytest tests. SQLAlchemy maps domain records to SQLite and Alembic manages the schema.
- `frontend/` contains React, strict TypeScript, Vite, react-i18next and Vitest. Recharts is installed for future charts.
- [Synthetic bank fixtures](examples/README.md) cover George and Raiffeisen exports. The backend tests validate the formats, parsers and import behavior.
- `docs/` contains the [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).
- `docker/` contains the Dockerfile, its build context exclusions and the Compose configuration.
- `.github/workflows/` validates both applications and the Docker deployment.

## Development

Install uv and Node.js 24 with npm. From the repository root, start the API in one terminal.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run uvicorn togetherly.main:app --reload --no-access-log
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

Open [Togetherly](http://127.0.0.1:8080) before the final command. The named volume `togetherly-data` persists at `/data` across container replacement. Removing the volume destroys its contents. Startup runs Alembic before Uvicorn. A failed migration prevents the server from starting.

Set `HOST_PORT` (8080), `TZ` (Europe/Vienna) or `DATABASE_PATH` (/data/togetherly.sqlite3) in the shell or an untracked root .env file. Keep the database inside /data for persistence. Outside Docker the default path is data/togetherly.sqlite3 relative to the backend working directory.

## Database

From `backend/`, run `uv run alembic upgrade head` before local startup and after schema updates. This creates missing parent directories and applies only pending revisions. Use `uv run alembic current` to see the revision and `uv run alembic check` to compare ORM metadata with a migrated development database.

For a **disposable test database only**, `uv run alembic downgrade base` drops all application tables. Never downgrade production financial data. Back up the database before upgrades. Stop the service before copying the database and any WAL sidecars.

The repository layer stores EUR cents, user profiles, households, accounts, categories, file digests and normalized transactions. It rejects duplicate file hashes per account. Migration 0002 adds nullable complete-period bounds and a separate secondary source date. Existing batches retain unknown coverage. Migration `0003` adds an immutable George routing digest without backfilling older records. Overlaps with those older George records require review unless the file is an exact repeat. See [architecture](docs/architecture.md) for invariants and session ownership.

### Development databases created before the description fix

The initial revision `0001` was edited to allow empty and whitespace-only descriptions. SQLite still requires a non-null string. A database already marked `0001` retains the old check because Alembic will skip that revision. Rebuilding the image alone will leave the check in place.

1. Stop all writers and back up the original database and sidecars privately. Leave the original intact.
2. Choose a **new, unused** database path. For example, from `backend/` run `DATABASE_PATH=data/review.sqlite3 uv run alembic upgrade head` after confirming the path is unused. For Docker, configure a new filename under `/data` and let startup initialize it.
3. If retaining records, use a local SQLite client to copy rows from a read-only backup into the new schema in a single transaction with foreign keys enabled. Copy users, households, household_members, categories, bank_accounts, import_batches and transactions in that order. Keep the new schema, triggers and Alembic version. Compare row counts, verify `PRAGMA integrity_check` returns `ok` and `PRAGMA foreign_key_check` returns no rows.
4. Point the application at the verified file with `DATABASE_PATH`. Keep the old file for rollback. Never use a downgrade to transfer financial data.

## Local bank ingestion

After upgrading the database, use the Python API with a committed household and active account. The caller supplies their UUIDs and the original CSV bytes. No HTTP endpoint or account setup UI is available.

```python
from togetherly.persistence.database import create_session_factory, open_engine
from togetherly.services.bank_import import import_statement

engine = open_engine()
try:
    result = import_statement(
        create_session_factory(engine), household_id, account_id, content
    )
finally:
    engine.dispose()
```

By default, coverage is unknown. A shared booking day requires review unless this is an exact file repeat. Only pass `coverage=CompleteCoverage(start, end)` from `togetherly.importers` when the export includes every booking on every date in that inclusive range, including days without bookings. Use calendar dates. See [ingestion guarantees](docs/architecture.md#bank-ingestion) before relying on automatic matching.

Check the outcome and warnings. An exact repeat retains the original batch and returns `coverage_not_updated` if a different coverage period was requested. Review-required and rejected files write nothing. Raiffeisen exports and George accounts without a registered IBAN require the caller to confirm ownership independently. Keep statement bytes and results private.

## Privacy

Development and Docker disable Uvicorn HTTP access logs because URLs contain household IDs and search terms. Keep `--no-access-log` enabled. The development proxy reports API connection failures without the URL. SQLAlchemy hides bound parameters. Application failures use fixed diagnostic codes without raw exceptions or tracebacks.

Never log request or response bodies, CSV data, descriptions, queries, IBANs, household or account IDs, fingerprints, file hashes or SQL parameters. Browser history and independently configured proxies can still retain URLs. Avoid debug tracing and SQL echo.

Dependency installation and image builds require network access. The running app uses local assets and same-origin requests with no external services or telemetry. Keep real exports, credentials, backups and private data outside the repository. Never enter banking credentials. SQLite storage is unencrypted. Restrict filesystem access to the database, sidecars and backups.

Keep the loopback binding until authentication and TLS are implemented. For future LAN access, retain the loopback port and put a local HTTPS reverse proxy in front of it. Bind the proxy to the private interface and restrict its firewall rules to trusted clients.
