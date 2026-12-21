# Contributor guidance

- Write source, comments, test descriptions and developer documentation in English. Use Python 3.12 with type hints, Ruff and strict TypeScript with ESLint and Prettier.
- Keep the modular monolith small. Isolate bank adapters, HTTP handlers and persistence from domain logic. Prefer composition and independently testable functions. Introduce interfaces only for concrete needs.
- Manage backend dependencies with uv and frontend dependencies with npm. Separate development tools from runtime dependencies. Commit both lockfiles with dependency changes. Verify clean installs with uv sync --locked and npm ci.
- Test behavior changes with pytest or Vitest, including failures and regressions. Run the README checks and smoke-test Compose for deployment changes. Keep documentation and configuration examples aligned with actual behavior. Mark future work clearly.
- Supply de-AT and en translations together for all UI changes including navigation, built-in categories, notifications, validation, charts and reports. Keep React strings in resources, identifiers stable and formatting locale-aware through Intl. Preserve bank descriptions, user category names and other user content verbatim. Move preferences to individual profiles with authentication.
- Use integer minor units or exact decimal arithmetic for money. Never use floating point for monetary calculations. Define deterministic rounding and test allocation totals. Manual overrides take priority over automatic classification. Ensure repeat imports are idempotent and historical settlements reproducible. Make decisions explainable and auditable.
- Keep runtime services and assets local. Prohibit external APIs, AI services, cloud storage, analytics and telemetry. Never collect banking credentials or log transaction data. Keep secrets, databases, uploads, backups and personal information out of Git and Docker contexts. Allow only explicitly reviewed synthetic CSV files under examples/ by exact Git exception. Keep loopback binding until authentication and TLS are ready.

## Clean Code Principles

- Follow the Single Responsibility Principle.
- Prefer small, descriptive functions.
- Use intention-revealing names.
- Avoid deeply nested control flow.
- Avoid magic numbers and duplicated logic.
- Prefer explicit types and interfaces.
- Make storage conversions explicit and test round trips for fields whose representation changes at the persistence boundary.
- Extract cohesive functionality into dedicated modules.
- Prefer composition over inheritance.
- Write self-explanatory code.
- Avoid comments that merely repeat the implementation.
- Avoid unnecessary abstractions and excessive fragmentation.

## Frontend Architecture

- Keep top-level application components focused on composition.
- Separate UI rendering from business and stateful logic.
- Extract stateful and reusable logic into custom React hooks.
- Keep HTTP requests and response validation in API modules.
- Use dedicated components for independently meaningful UI elements.
- Prefer descriptive event handlers over complex inline callbacks.
- Keep JSX readable and avoid deeply nested rendering logic.
- Validate external API responses at runtime.
- Keep financial calculations outside presentation components.
- Keep localization resources separate from UI implementations.
- Preserve clear component and module boundaries.
- Refactor growing components before adding further responsibilities.

## Code Review Guidelines

- Review responsibility boundaries, not only correctness.
- Identify unnecessarily large functions and components.
- Reject duplicated business logic.
- Verify that functionality can be tested independently.
- Prefer maintainability and readability over clever implementations.
- Provide constructive feedback and suggest improvements rather than only pointing out issues.
