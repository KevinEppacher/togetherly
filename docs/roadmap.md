# Roadmap

The local shell, translations, health endpoint, tests and Compose deployment form the foundation. The following phases are planned.

1. **Local accounts and storage.** Add local authentication, individual preferences, SQLite migrations, audit history, local backups and exports. Require transport security before LAN use.
2. **Transaction ingestion.** Build isolated George and Raiffeisen CSV importers, a normalized transaction model, duplicate protection, transaction filtering and search.
3. **Classification and review.** Add configurable categories, rule-based merchant recognition and categorization, configurable relevance thresholds and detection of significant unclassified transactions. Detect recurring payments, aggregate small recurring expenses and reconcile refunds and transfers.
4. **Allocation and settlement.** Support personal and shared expenses, customizable sharing rules, percentage and fixed-amount allocations and individual transaction exceptions. Calculate monthly settlements with shared confirmation and reproducible history.
5. **Reporting.** Add financial charts, category breakdowns and localized settlement reports.
