# Architecture

Togetherly is a modular monolith. Uvicorn serves FastAPI under /api and the bundled React app. Browser navigation falls back to index.html. Vite proxies /api during development. GET /api/health reports process availability only.

## Frontend

`App` resolves the URL through `useHouseholdRoute`. Only the initial visit to `/` consults the household preference. `Workspace` loads members and accounts and passes household data to the selected page. `api/routes.ts` builds navigation and batch links. Invalid household URLs show a localized error.

Pages compose feature components under `components/accounts`, `components/imports` and `components/transactions`. Data flows down through props and controls report actions through callbacks.

- The accounts page selects the editing target. The list uses masked account summaries. Editing loads the full account for the shared create and edit form.
- `useStatementImport` owns the selected account, original file, confirmation, coverage declaration and submission result. The form composes selectors and a result panel. Uploads require explicit submission and never retry automatically.
- `useTransactions` owns applied filters, sorting, pagination and record and category queries. Only the optional batch ID is written to the household transaction URL. The page selects the detail dialog independently of the table.
- `domain/` contains deterministic filter serialization and file and coverage checks. Monetary values remain minor-unit strings. `i18n/financial.ts` uses BigInt and Intl for exact localized formatting.

`api/client.ts` centralizes uncached same-origin requests and structured write errors. The households, accounts, transactions and imports modules define endpoint paths and decode responses with the primitive, object and list checks in `api/validation.ts`. Import responses can contain structured rejection results even on HTTP errors. `useResource` aborts superseded reads and ignores late completions. `useSubmission` tracks pending writes and error codes.

`ServerStatus` translates the status, formats the check time and offers retry after a failure. Its `useServerHealth` hook owns the current attempt, result and completion time. It checks on mount and manual retry only. Each attempt has an eight-second deadline. Retry and unmount cancel the previous request and clear its timer. Late results from cancelled checks are ignored.

`api/health.ts` validates the response before the hook marks the server online. Language changes rerender the result without issuing another request.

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
- A category preserves its exact name. The mapper derives a household-unique comparison key by trimming outer whitespace and applying Unicode case folding. An optional lowercase system key identifies a built-in category independently of translation. System categories use localized labels until renamed. User names are displayed verbatim.
- An import batch records a provider, account, import time and lowercase SHA-256 digest. The digest covers the original file bytes and is unique per account. No filenames, paths or source files are stored.

## Transaction lifecycle

A transaction belongs to one account and a matching batch. Composite foreign keys enforce provider, membership and batch relationships. The storage row also carries the household ID so SQLite can enforce that both account and optional category belong to that household. Account and category archival preserves history. Referenced parents cannot be deleted.

EUR amounts are signed 64-bit integer cents. Conversion accepts finite Decimal values with at most two fractional digits and never rounds. Negative values represent outflows and positive values inflows. Neither sign implies a sharing or income decision. Identical dates, amounts and counterparties are legitimate. Overlap matching preserves their multiplicity.

The domain and a SQLite update trigger protect imported facts. Only the optional category assignment can change on an existing transaction. Descriptions must be strings. Empty and whitespace-only strings are valid, including blank George Buchungs-Details fields. Descriptions and counterparty fields remain verbatim. Booking and value dates are calendar dates. Application timestamps use aware UTC datetimes serialized as ISO text with an explicit offset. Source timestamps retain supplied offsets or remain naive. Bank-specific timezone and timestamp meanings are unverified. Settlement periods use inclusive booking dates.

## Bank ingestion

### Parsing and normalization

The framework-independent `BankImporter` protocol exposes a provider and `parse(content, limits=...)`. It returns an immutable `ParsedStatement` with a tuple of `ParsedRecord` values. IDs and categories are absent. `parse_statement` selects a candidate from the BOM and validates the whole export, including the delimiter and row shape. `detect_provider` performs the same validation without relying on filenames. An explicit provider must agree with the content and account.

- `GeorgeCSVImporter` reads UTF-16 LE with BOM, comma-separated fields and 13 named headers. It rejects missing, additional or repeated columns. Source account names and whitespace-free uppercase IBANs must agree across rows. The partner name, partner IBAN and original details are preserved, with absent partner fields mapped to null. Only a digest of additional routing fields crosses the parser boundary.
- `RaiffeisenCSVImporter` reads UTF-8 with BOM, semicolon-separated records and six fields without a header. The primary date is the booking date. The unverified secondary date is stored as `secondary_date`, independently of `value_date`. The colon-delimited millisecond timestamp is stored without a timezone. The whole German description is preserved. No counterparty or reference is inferred from free text.
- Both use strict DD.MM.YYYY dates and signed EUR amounts with a decimal comma and two digits. Only George accepts period grouping. Decimal conversion rejects invalid precision and signed 64-bit overflow. Both leave the value date and source reference unset.
- Parsing stays in memory. `ImportLimits` defaults to 8 MiB and 25,000 data records per file. Python's CSV field limit also applies. Errors expose stable codes, optional one-based logical record positions (including George's header) and field identifiers. Never log inputs, parsed objects or account identifiers.

### George routing metadata

George rows carry a SHA-256 discriminator over the compact UTF-8 JSON array `["george-routing-v1", partner_account, routing_code, bic]`, with no ASCII escaping or padding between elements. The fields come from `Partner Kontonummer`, `Bankleitzahl` and `BIC/SWIFT`, respectively, even when a partner IBAN exists. The parser removes whitespace from each identifier, uppercases the BIC and preserves leading zeros. Array positions separate fields regardless of CSV quoting, delimiters, line endings or row order. The original description is untouched.

Empty identifiers are empty strings. Even three empty fields yield a digest, distinguishing observed blanks from missing historical data. `Empfänger-Überprüfung` and `Diese IBAN ist registriert auf` describe verification or registration state that can change independently of the payment, so they are excluded.

Only `source_metadata_hash` is stored for these three identifiers. It is an optional, immutable 64-character lowercase hexadecimal value with no uniqueness constraint. It cannot verify a bank transaction ID. Treat it as sensitive because deterministic hashes can link records and low-entropy identifiers may be guessed. Never log routing data, transaction fingerprints or metadata hashes.

### Atomic import and identity

`services.bank_import.import_statement` accepts a session factory, household and account IDs, raw bytes and optional provider, coverage and limits. It owns a fresh transaction. The first SQL statement is a zero-row UPDATE that reserves SQLite's writer lock before any reads. This serializes account checks, digest lookup, parsing, overlap analysis and writes across processes using the database. Large files can delay other writers. Lock timeouts and SQLAlchemy failures return `persistence_failure` after rollback. Repository functions never commit. The database retains its unique account/digest constraint.

The account must be active in the specified household and match the provider and currency. George source IBANs must match a registered IBAN. Without one, or for Raiffeisen where the account IBAN is absent from the file, the caller chooses the account and receives `ownership_unverified`. Matching an IBAN establishes consistency only. No account is created or modified.

Exact repeats use SHA-256 of the original bytes scoped to the account. They are revalidated for ownership and counts and return the original batch without revising its coverage. A distinct accepted file receives a new batch, even when all its records already exist.

### Overlap policy

Coverage defaults to unknown. `CompleteCoverage(start, end)` declares every booking day in an inclusive interval complete. The caller must know this independently. Every row must fall inside the interval. Empty files are rejected. The service never infers completeness from record extrema.

- Unknown coverage compares only observed booking days against prior observed days and declared complete intervals, including empty days. Any intersection requires review. A new complete interval containing historical rows of unknown coverage also requires review. Migration 0002 leaves prior coverage and secondary dates null.
- For complete snapshots, matching is account-scoped by the history query. The v2 fingerprint is SHA-256 of compact UTF-8 JSON with no ASCII escaping, separators comma and colon, and the following ordered array. `["v2", provider, booking_date, secondary_date, amount_minor, currency, description, counterparty_name, counterparty_iban, source_timestamp, source_reference, source_metadata_hash]`. Dates and timestamps use Python ISO format. Missing values are JSON null. No UUID, category or import time participates. Fingerprints are recomputed from immutable facts using the existing account/date index and are never unique constraints.
- Revision `0003` adds the nullable hash with a format check and an update trigger. Upgrading from `0002` leaves existing rows untouched. V1 omitted the final field. There are no persisted matching keys to rewrite. Raiffeisen records consistently use null and can be compared using v2. Complete overlaps with historical George rows lacking a hash require review (`ambiguous_overlap`). A changed routing digest that removes a previous occurrence produces a conflicting snapshot. Exact file repeats still use the original file digest.
- Each previous occurrence consumes one matching incoming occurrence. Two identical payments followed by a complete snapshot of three add one payment. Missing occurrences, changed records and omitted previously populated days cause `conflicting_snapshot`. A changed timestamp can therefore require review. Timestamps are neither unique IDs nor assumed stable. Equal normalized facts cannot prove real-world identity. Never discard historical rows to resolve a discrepancy.

### Results and extension

`ImportResult` contains the account and provider, optional batch ID, verification status, warnings, errors and booking bounds. Total and bounds describe a fully parsed file. Parsing stops at the first error, with zero total and no bounds if incomplete. Invalid count is one for a record-positioned failure and zero for file or account failures.

- `imported` counts newly committed rows and matched duplicates.
- `already_imported` counts every row as a duplicate and writes nothing. It returns the original batch ID and `duplicate_file`. A different explicit coverage request also produces `coverage_not_updated`, including when the original coverage was unknown. Omitted or identical coverage produces no extra warning. An exact repeat never applies a new declaration.
- `review_required` reports incoming rows on uncertain dates and separately counts missing historical occurrences from complete snapshots. A missing day can have zero incoming rows. No candidates are committed or counted as duplicates.
- `rejected` reports errors and zero imported rows. Neither review nor rejection retains a pending batch. Ambiguous statement reconciliation remains future work. Expense review operates on committed bookings only.

To add a provider, extend the provider enum and migrate the database provider check. Implement the protocol, add deterministic format selection and reject ambiguous candidates. Define account verification, source metadata and fingerprint compatibility before enabling writes. Add reviewed synthetic examples, parser tests and persistence, overlap and concurrency tests.

## Storage lifecycle

Alembic owns the schema. Docker runs `alembic upgrade head` before starting Uvicorn. Application imports never create tables. Each connection enables foreign keys, WAL for local concurrent readers and a five-second busy timeout. Keep the database on local storage.

### Logging boundaries

Development and Docker run Uvicorn with `--no-access-log`. Vite replaces HTTP proxy errors with `api_proxy_failure`. Never log paths, search terms, request or response bodies, CSV rows, transaction descriptions, IBANs, household or account IDs, fingerprints or file hashes.

SQLAlchemy uses `hide_parameters=True` for bound values. Driver messages and SQL text can still contain private data. Keep SQL parameterized and echo disabled. API and import database failures log `persistence_failure` without exception details. Validation and parsing return stable codes. HTTP middleware catches unexpected failures before Starlette can forward tracebacks to Uvicorn, logs `internal_error` and returns a generic 500 if the response has not started.

These controls do not protect browser history, external proxy logs, debug traces or unencrypted SQLite files. Keep the service on loopback until authentication and TLS are available.

Entity-specific functions in `persistence/mappers.py` explicitly map values in both directions. For example, `transaction_to_orm_values(transaction, household_id)` includes the storage-only household key and `transaction_from_row(row)` reconstructs a frozen transaction.

Use `open_engine()` with DATABASE_PATH or an explicit test path. The caller owns the engine and disposes it on shutdown. Create a session factory with `create_session_factory(engine)` and use `with factory.begin() as session:` per unit of work. Repository functions execute without committing. Register a batch and insert its transactions in one block. Let failures escape the block for atomic rollback. Household queries can filter by account and inclusive booking dates and order by booking date then UUID.

## Shared expenses

Revision `0004` adds five tables without rewriting transaction facts. Household setup and application startup seed missing catalog entries. Startup reconciles automatic decisions to repair stale classifications from older versions. New imports write decisions in the import transaction. The transaction queries use the decision category and fall back to the original assignment. Unchanged bytes, duplicate detection and import verification stay in the bank layer.

### Classification and review

Local word matches suggest categories such as groceries for BILLA and SPAR. No merchant suggestion implies a shared obligation. Review stores manual category and allocation independently. New rules search for a case-folded substring in either field after collapsing whitespace. Explicit exact and single-field rules retain their meaning. Rule JSON stores optional inclusive minimum and maximum magnitudes as decimal strings of cents. Missing limits remain unbounded without a schema migration. Preview uses detached decision copies and the same classification, eligibility and split functions as imports. Backend match fragments preserve the original text for safe React highlighting.

Rule evaluation compares active account, owner and household matches in that order, independently for each field. Amount constraints break ties within each scope. Category-only rules do not supply a financial decision. Incompatible winners at the same scope return to review. An unspecified category (including the legacy Unknown placeholder) and an unresolved allocation contribute no winner to that field. Equal winning outcomes agree. Conflicts carry rule IDs and definitions for inspection. Preview substitutes the edit by ID, and a duplicate draft displays the existing rule.

Rule changes and reclassification share the same SQLite writer transaction. The writer reservation precedes the household-scoped uniqueness check, so concurrent creates serialize. The signature combines normalized pattern, mode, source field, both scopes, inclusive bounds and both outcomes. Names and activation state are excluded so an inactive match can be reactivated. Existing duplicate rows remain until explicitly removed. Edits reclassify the union of previous and new matches, and deletion reclassifies the removed rule’s matches. Manual fields are protected. Archiving retains prior category IDs and requires deactivating dependent rules first.

The household-scoped `POST /decisions/reset` accepts transaction IDs and a field choice of `category`, `allocation` or `both`. It validates the whole selection before releasing manual fields and rerunning classification for those IDs in the writer transaction. The other manual field stays protected. Explicit refund links retain their allocation. Explicitly excluding the credit clears its live link.

### Financial calculation

The household minimum defaults to 1,000 cents. Known income, registered household IBAN transfers and recognized internal movements are outside settlement. A manual allocation or explicit allocation rule can resolve an uncertain outgoing transfer. Known internal movements remain protected. Positive amounts never enter automatically. The minimum applies per outgoing expense before manual allocations and rules. Explicit exclusions and smaller expenses stay visible. Missing categories or responsibilities require review. The calculation requires exactly two member IDs.

The account owner paid the expense. Shared responsibilities use integer division with any odd cent assigned to the payer. A personal expense assigns the full amount to the specified member or to the original payer when the allocation is `payer`. A member’s balance is net paid minus assigned responsibility. The negative balance funds the positive balance. Amounts use Python integers and decimal strings over HTTP. The browser formats exact values with BigInt and uses approximate chart coordinates only for drawing.

Only explicit refund links reverse expenses. The original booking must be included and no later than the credit. Total linked credits cannot exceed its value. Credits reduce the receiving member’s net payments on the credit booking date. Responsibility corrections equal the difference between the remaining split before and after each refund, ordered by booking date and transaction ID. The minimum never independently excludes a linked credit.

Review flags refund wording, expense categories and rule evidence, exact normalized non-generic merchant or description matches and matching counterparty IBANs from outgoing bookings through the credit date. Same-day expenses supply evidence first. Known salary, internal movements and manually dismissed credits stay out of the pending queue. A credit without evidence remains available under incoming payments. Detection never assigns a purchase.

Review and settlement use the same allocation pass. The credit booking date sets the historical cutoff independently of display filters. For each original and earlier correction, use the unique open or settled snapshot covering its date and ending before the credit. Use live data where no such period exists. Index live and saved links by transaction ID so editing or removing a live link cannot erase a previously accounted partial refund or count it twice. Provisional and superseded revisions supply no financial history. Missing rows, overlapping coverage or inconsistent original facts, splits or running balances require review. Candidates and assignments also reserve later linked credits and reject backdated changes that would invalidate a frozen correction.

### Reports and history

Gross rankings aggregate every matching outgoing expense before refunds, including unresolved and excluded rows. They omit income and transfers. Partner charts group gross payments from report lines by category and payer using BigInt. The default view requires included shares. The broader view also includes unresolved and excluded expenses. Periods use inclusive booking dates. Recommendations follow the latest non-superseded, non-provisional end date through today in the household timezone. Coverage requires uninterrupted explicitly declared intervals for each active account and archived accounts used in the period, with an account for each member. Observed booking bounds never prove coverage.

A save recalculates inside the SQLite writer transaction. The client must return the live report version, a SHA-256 digest of the canonical report JSON with an empty version. A mismatch returns HTTP 409 before insertion. Older snapshots deserialize with an empty version. The immutable JSON report stores member and category displays, payment and responsibility totals, threshold, provenance, coverage, ranking, lines and corrections. SQLite triggers prevent report and completion updates or deletion. A same-period correction links to the current revision. History derives supersession from that link and displays frozen reports. Partial overlaps require confirmation. Provisional snapshots cannot be settled. An open snapshot can receive a separate completion timestamp. There are no automatic transfers, payment matching, cross-period totals or balance carry-overs.
