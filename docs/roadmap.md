# Roadmap

The local shell, translations, health endpoint and Compose deployment are in place. The backend supports household records, categories, normalized transactions, account-scoped file uniqueness, date queries and versioned SQLite migrations. The test suite validates [synthetic George and Raiffeisen fixtures](../examples/README.md) independently of the application. The local Python ingestion service now supports both providers, exact file repeats, complete-period matching and structured review results. The following phases are planned.

1. **Local accounts and storage.** Add local authentication, profile preference controls, audit history, local backups and exports. Require transport security before LAN use.
2. **Transaction ingestion.** Add authenticated CSV upload, account selection, import reports, ambiguous overlap review, interactive transaction filtering and search. Confirm bank timestamp semantics before interpreting local times.
3. **Classification and review.** Add configurable categories, rule-based merchant recognition and categorization, configurable relevance thresholds and detection of significant unclassified transactions. Detect recurring payments, aggregate small recurring expenses and reconcile refunds and transfers.
4. **Allocation and settlement.** Support personal and shared expenses, customizable sharing rules, percentage and fixed-amount allocations and individual transaction exceptions. Calculate monthly settlements with shared confirmation and reproducible history.
5. **Reporting.** Add financial charts, category breakdowns and localized settlement reports.
