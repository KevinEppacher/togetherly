# Architecture

Togetherly is a modular monolith. In production one Uvicorn process serves FastAPI routes under /api and the bundled React app. Browser navigation falls back to index.html while missing API routes and static assets return 404. Vite proxies the same API paths during development. GET /api/health reports process availability only.

The application factory resolves DATABASE_PATH at startup. The following modules will be introduced as features need them.

| Module | Responsibility |
| --- | --- |
| api | Validate requests with Pydantic and dispatch use cases |
| auth | Authenticate local users and manage profile preferences |
| importers | Decode bank-specific exports into normalized records |
| models | Define framework-independent domain values and invariants |
| classification | Apply merchant and category rules with traceable explanations |
| review | Surface relevant unresolved items and capture manual overrides |
| rules | Resolve personal and shared allocations and exceptions |
| settlement | Compute reproducible monthly results and track partner confirmation |
| persistence | Map records with SQLAlchemy, migrate SQLite with Alembic and enforce import uniqueness |

Domain code receives explicit inputs and depends on neither HTTP nor ORM types. Import identity must distinguish legitimate repeated payments while preventing duplicates on reimport. Preserve original descriptions. Record decision inputs, rule versions, manual changes and rounding outcomes so historical settlements can be reconstructed after settings change. Keep audit records local and separate from diagnostic logs.

The UI uses stable identifiers and translates built-in labels at display time. Language selection currently lives in browser storage. Authenticated profiles will own individual preferences when available.
