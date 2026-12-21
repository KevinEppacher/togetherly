# Architecture

Togetherly is a modular monolith. Uvicorn serves FastAPI under /api and the bundled React app. Browser navigation falls back to index.html. Vite proxies /api during development. GET /api/health reports process availability only. No financial endpoints exist yet.

## Frontend

`App` composes `Header` and `HomePage`. The header groups the decorative logo, brand and accessible language selector. The home page presents the heading, privacy message and `ServerStatus`. Component classes scope layout and styling in `style.css`.

`ServerStatus` translates the status, formats the check time and offers retry after a failure. Its `useServerHealth` hook owns the current attempt, result and completion time. It checks on mount and manual retry only. Each attempt has an eight-second deadline. Retry and unmount cancel the previous request and clear its timer. Late results from cancelled checks are ignored.

`api/client.ts` fetches uncached same-origin JSON with an abort signal and rejects HTTP failures. `api/health.ts` validates the response before the hook marks the server online. Language changes rerender the result without issuing another request.

Local i18next resources provide Austrian German and English. A saved selection takes priority over browser detection. Unsupported browser languages fall back to English. The i18n module updates the document language and supplies locale-aware date, number and currency formatters.

Vitest tests the API against simulated responses and the hook with controlled requests and timers. React Testing Library exercises language restoration, shell rendering and retry behavior through the visible UI.

## Domain and relationships

Frozen Python dataclasses in `togetherly.models` validate values independently of HTTP and SQLAlchemy. Each entity declares its own UUID and timestamp fields and calls shared validators directly. The package re-exports public types from `household.py` (users, households and memberships), `banking.py` (providers, accounts and batches), `category.py` and `transaction.py`. Currency and minor-unit conversion live in `money.py`. Shared text, identifier and UTC helpers live in `validation.py`. UUIDs identify records independently of display names and translations.

```mermaid
erDiagram
    USER ||--o{ HOUSEHOLD_MEMBER : joins
    HOUSEHOLD ||--o{ HOUSEHOLD_MEMBER : includes
    HOUSEHOLD_MEMBER ||--o{ BANK_ACCOUNT : owns
    HOUSEHOLD ||--o{ CATEGORY : defines
    BANK_ACCOUNT ||--o{ IMPORT_BATCH : receives
    BANK_ACCOUNT ||--o{ TRANSACTION : records
    IMPORT_BATCH ||--o{ TRANSACTION : contains
    CATEGORY o|--o{ TRANSACTION : classifies
```

- A user has a display name and preferred locale (en or de-AT). Authentication is deferred. The UI still saves language locally until individual profiles are connected.
- A household sets the currency and reporting timezone, initially EUR and Europe/Vienna by default. A unique membership links each user and household without a size limit.
- Each account owner must be a household member. George and Raiffeisen are stable provider identifiers. Optional account IBANs are uppercased with whitespace removed and unique per household. Normalization does not verify bank validity.
- A category preserves its exact name. The mapper derives a household-unique comparison key by trimming outer whitespace and applying Unicode case folding. An optional lowercase system key identifies a built-in category independently of translation. No catalog or sharing policy is implied.
- An import batch records a provider, account, import time and lowercase SHA-256 digest. The future importer must hash the original file bytes. A repeated digest for the same account fails. No filenames, paths or source files are stored.

## Transaction lifecycle

A transaction belongs to one account and a matching batch. Composite foreign keys enforce provider, membership and batch relationships. The storage row also carries the household ID so SQLite can enforce that both account and optional category belong to that household. Account and category archival preserves history. Referenced parents cannot be deleted.

EUR amounts are signed 64-bit integer cents. Conversion accepts finite Decimal values with at most two fractional digits and never rounds. Negative values represent outflows and positive values inflows. Neither sign implies a sharing or income decision. Identical dates, amounts and counterparties are legitimate. Detection of overlapping exports belongs to future importers.

The domain and a SQLite update trigger protect imported facts. Only the optional category assignment can change on an existing transaction. Descriptions must be strings. Empty and whitespace-only strings are valid, including blank George Buchungs-Details fields. Descriptions and counterparty fields remain verbatim. Booking and value dates are calendar dates. Application timestamps use aware UTC datetimes serialized as ISO text with an explicit offset. Source timestamps retain supplied offsets or remain naive. Bank-specific timezone and timestamp meanings are unverified. Future reports will use household timezones.

## Storage lifecycle

Alembic owns the schema. Docker runs `alembic upgrade head` before starting Uvicorn. Application imports never create tables. Each connection enables foreign keys, WAL for local concurrent readers and a five-second busy timeout. Keep the database on local storage. SQLAlchemy hides bound parameters in errors. Do not log records or file contents.

Entity-specific functions in `persistence/mappers.py` explicitly map values in both directions. For example, `transaction_to_orm_values(transaction, household_id)` includes the storage-only household key and `transaction_from_row(row)` reconstructs a frozen transaction.

Use `open_engine()` with DATABASE_PATH or an explicit test path. The caller owns the engine and disposes it on shutdown. Create a session factory with `create_session_factory(engine)` and use `with factory.begin() as session:` per unit of work. Repository functions execute without committing. Register a batch and insert its transactions in one block. Let failures escape the block for atomic rollback. Household queries can filter by account and inclusive booking dates and order by booking date then UUID.

Future bank adapters will remain isolated from classification, review, sharing rules and settlement logic. Manual decisions will override automatic rules. Audit history and snapshots of rule inputs will support reproducible settlements.
