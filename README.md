# Togetherly

Togetherly is a local, self-hosted web app for two partners to review George and Raiffeisen Mein ELBA statements, divide EUR expenses and keep a settlement history. Use synthetic data only. There is no authentication or TLS.

## Try a settlement

1. Create a household with two members. Under **Accounts**, register one account for each partner. Import the [synthetic September 2026 statements](examples/README.md) into their respective accounts. For these complete examples declare 1–30 September. Only make this declaration for a full export. Duplicate files retain their original coverage.
2. Open **Settings** to rename, add or archive categories and adjust the EUR 10 minimum. Smaller expenses stay in gross statistics, even if a rule or manual decision would share them. Zero disables the minimum.
3. Open **Settlement** and select September 2026. Both booking dates are inclusive. By default, the next period starts the day after the latest open or settled period and ends today in the household timezone. Provisional and superseded snapshots do not advance the start. On first use the app starts from the earliest booking or the first day of this month if there are no bookings.
4. Work through the largest expenses first. Check the category, then select either member, split equally, skip or exclude. A one-time choice is saved immediately. Select **Remember as a rule** first to edit a reusable keyword instead. A fixed person always owes the cost, while **Original payer** follows the account owner. **Review** also supports bulk decisions and corrections.
5. Check possible refunds in **Review**. Select a single credit and link the original included expense. For other credits use the incoming filter. Exclude unrelated credits. Known income and internal transfers do not count as spending.
6. On the dashboard select September 2026 or a custom period. The ranking, donut and member bars show gross outgoing spending by category. Filter by member, account or expense type and follow a category to inspect bookings. The reimbursement uses net included expenses only.
7. Open **Settlement** to check coverage, expenses, shares and the proposed reimbursement. Each partner’s balance equals payments minus assigned costs. The original payer takes the extra cent on odd equal splits. Missing statements, incomplete coverage and unresolved eligible items make the result provisional.
8. Save the settlement. Provisional saves and overlaps need explicit acknowledgement. Open **Settlement history** to inspect the frozen breakdown or create a correction for the same dates. Only the latest open revision can be marked settled. Do this after actual payment or when nothing is due. No money moves automatically. Do not reimburse overlapping periods or superseded revisions twice.

### Correcting decisions and refunds

Manual category and responsibility choices stay in effect when rules change. Choosing **Unresolved** also counts as a manual choice. To follow the current rules again, open **Review**, switch the status to **All** if needed, select one or more bookings, choose the field or both fields and click **Apply automatic rules**. Missing or conflicting decisions return to review. Resetting preserves explicit refund links.

A credit with a refund keyword, a recognized expense category or rule, or a matching merchant or IBAN from outgoing payments can make a settlement provisional. Review each flagged credit. Link it to the original purchase or explicitly exclude it. To find a missed refund, check incoming payments. Changed merchant descriptions can escape detection. A matching name or amount never creates a link automatically.

Earlier open and settled reports preserve both the original split and partial refunds. A €100 expense with €50 already refunded has €50 left even if someone changes the live decisions. If earlier reports overlap or disagree, check the saved periods and correct the relevant revision before linking another credit. Changing a live decision leaves saved results intact.

For a missed refund in a saved period, select the incoming credit in **Review**, link the original expense and apply the decision. Review the reopened period, resolve outstanding bookings, check coverage and save a revision. Until then, conflicting later refunds require review. A provisional revision cannot replace a finalized result. For older provisional revisions, the last open or settled ancestor remains the reference for refunds and the next period. A valid revision replaces the full result while preserving the original snapshot. Compare the revised balance with transfers already made, including their direction, and settle only the difference. Togetherly does not track or reverse those transfers.

### Recurring expenses

A keyword such as `BILLA` matches either field, ignoring case and repeated whitespace. Use advanced options to narrow the match or customize its name. Existing exact and single-field rules retain their settings. Both EUR limits are inclusive. For example, assign Trafik up to 20.00 to the original payer and from 20.01 to both partners. The household minimum still applies first.

Open the match count in **Rules** to see a read-only simulation across all imported bookings. Keyword hits include ignored rows. Effective totals include partial matches, with manual choices preserved per field. Account rules outrank member rules, then household rules. Within each scope, amount-limited rules win. Conflicting choices require review. Category-only rules leave responsibility to other applicable rules or manual review.

Saving, enabling, disabling or removing a rule immediately updates affected bookings from both accounts. Edits cover the old and new matches. Leave either category or responsibility unspecified to let a compatible rule supply it. If two rules disagree, inspect the highlighted choices and edit or disable one. A different name alone cannot create a new rule. Existing duplicates are flagged in **Rules**. Inspect the matching rule before explicitly removing a redundant copy. A changed calculation in another tab prevents saving until you refresh and review it. Saved reports stay frozen.

## Repository

- `backend/` contains the Python 3.12 FastAPI package, Pydantic response types and pytest tests. SQLAlchemy maps domain records to SQLite and Alembic manages the schema.
- `frontend/` contains React, strict TypeScript, Vite, react-i18next and Vitest. Recharts renders the local dashboard.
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

Compose mounts `../data:/data` relative to `docker/docker-compose.yml`. SQLite lives at **`data/togetherly.sqlite3` in the repository root**. Container replacement and `docker compose down` preserve it. Deleting the checkout or cleaning ignored files can destroy it. Keep private backups outside the repository.

**Migrate an existing named volume before starting the new configuration.** An empty directory starts a new database. Compose does not copy old records.

### Directory permissions and startup

Run from the repository root. The image uses UID and GID 10001. SQLite needs read, write and traversal access to the directory to create and remove WAL and SHM files, plus read and write access to existing database files. On Linux with standard Docker, prepare an empty directory using POSIX ACLs (package `acl`).

```sh
mkdir -p data
chmod 700 data
setfacl -m u:10001:rwx data
```

Alternatively, create a new container-owned directory with `sudo install -d -m 0700 -o 10001 -g 10001 data`. For rootless or remapped Docker, grant access to the corresponding mapped host UID. Avoid world-writable permissions. Git and the Docker build context exclude the entire directory, including `togetherly.sqlite3-wal` and `togetherly.sqlite3-shm`.

After preparing fresh storage or completing the migration below, start Togetherly.

```sh
docker compose -f docker/docker-compose.yml up --build --wait
curl -fsS http://127.0.0.1:8080/api/health
```

Open [Togetherly](http://127.0.0.1:8080). Stop it with `docker compose -f docker/docker-compose.yml down`. Startup runs Alembic before Uvicorn. A failed migration prevents the server from starting.

Defaults are `HOST_PORT=8080`, `TZ=Europe/Vienna` and `DATABASE_PATH=/data/togetherly.sqlite3`. Keep Docker paths inside `/data`. Local backend development defaults to `backend/data/togetherly.sqlite3` when run from `backend/`.

### Migrate the previous named volume

1. Stop all writers. Before replacing the old container, identify its volume with `docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' togetherly`. If the container is gone, use `docker volume ls`.
2. Prepare an empty host-owned `data/` with the ACL commands above. If it contains files, back them up separately. Never merge databases or mix sidecars from different copies.
3. Run this Linux example from the repository root. Adjust `volume` and `db` to match the old deployment and retain any matching `DATABASE_PATH` override. The helper mounts the original volume read-only and archives all files together.

```sh
(
  set -eu
  umask 077
  volume=togetherly_togetherly-data
  db=togetherly.sqlite3
  docker compose -f docker/docker-compose.yml stop
  docker volume inspect "$volume" >/dev/null
  test -z "$(docker ps -q --filter volume="$volume")"
  test -d data && test -z "$(ls -A data)" || exit 1
  docker compose -f docker/docker-compose.yml build
  backup=$(mktemp -d "$HOME/togetherly-backup.XXXXXXXX")
  echo "Keep the private backup in $backup"
  docker run --rm --network none --entrypoint tar \
    --mount "type=volume,source=$volume,target=/old,readonly" \
    togetherly -C /old -cf - . > "$backup/data.tar"
  tar --no-same-owner --no-overwrite-dir -xf "$backup/data.tar" -C data
  test -s "data/$db"
  setfacl -m u:10001:rw "data/$db"*
  docker compose -f docker/docker-compose.yml run --rm --no-deps -T \
    --entrypoint python togetherly - <<'PY'
import os, sqlite3
from pathlib import Path
path = Path(os.environ["DATABASE_PATH"])
assert path.is_file()
with sqlite3.connect(path) as db:
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    assert db.execute("SELECT version_num FROM alembic_version").fetchone()
PY
)
```

4. Only after the checks pass, start Compose and verify the expected households, transactions and settlement history. Keep the original named volume and private archive intact. If verification fails, stop the new container and investigate using a separate copy. Avoid volume pruning and `down -v`.

## Database

From `backend/`, run `uv run alembic upgrade head` before local startup and after schema updates. This creates missing parent directories and applies only pending revisions. Use `uv run alembic current` to see the revision and `uv run alembic check` to compare ORM metadata with a migrated development database.

For a **disposable test database only**, `uv run alembic downgrade base` drops all application tables. Never downgrade production financial data. Back up the database before upgrades. Stop the service before copying the database and any WAL sidecars.

The repository layer stores EUR cents, user profiles, households, accounts, categories, file digests and normalized transactions. It rejects duplicate file hashes per account. Migration 0004 adds household expense settings, decisions, rules, immutable reports and separate completion records. Migration 0002 adds nullable complete-period bounds and a separate secondary source date. Existing batches retain unknown coverage. Migration `0003` adds an immutable George routing digest without backfilling older records. Overlaps with those older George records require review unless the file is an exact repeat. See [architecture](docs/architecture.md) for invariants and session ownership.

### Development databases created before the description fix

The initial revision `0001` was edited to allow empty and whitespace-only descriptions. SQLite still requires a non-null string. A database already marked `0001` retains the old check because Alembic will skip that revision. Rebuilding the image alone will leave the check in place.

1. Stop all writers and back up the original database and sidecars privately. Leave the original intact.
2. Choose a **new, unused** database path. For example, from `backend/` run `DATABASE_PATH=data/review.sqlite3 uv run alembic upgrade head` after confirming the path is unused. For Docker, configure a new filename under `/data` and let startup initialize it.
3. If retaining records, use a local SQLite client to copy rows from a read-only backup into the new schema in a single transaction with foreign keys enabled. Copy users, households, household_members, categories, bank_accounts, import_batches and transactions in that order. Keep the new schema, triggers and Alembic version. Compare row counts, verify `PRAGMA integrity_check` returns `ok` and `PRAGMA foreign_key_check` returns no rows.
4. Point the application at the verified file with `DATABASE_PATH`. Keep the old file for rollback. Never use a downgrade to transfer financial data.

## Local bank ingestion

After upgrading the database, use the Python API with a committed household and active account. The caller supplies their UUIDs and the original CSV bytes. The same import service powers the browser upload form.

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
