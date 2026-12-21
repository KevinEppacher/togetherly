# Togetherly synthetic bank fixtures

All accounts, personal identities, dates, amounts, references and payment relationships are fictional and independently created. Public merchant names appear only as illustrative examples. AT00 identifiers are deliberately invalid IBANs and must never be used for payments.

## Accounts

- George: Synthetic Alex, `AT000000000000000001`.
- Raiffeisen: Synthetic Robin, `AT000000000000000002`.
- The Raiffeisen format does not expose the account owner's IBAN separately. Assign the account explicitly when importing.

## Files

Each bank has 16 scenario CSV files and one coordinated September 2026 monthly statement. Category files are independent parser scenarios, not additional months of the coordinated household history. Import them into isolated test accounts or clean databases; do not aggregate all fixtures as one real household ledger.

Categories: housing, utilities, insurance, groceries, household, pets, mobility, leisure, restaurants, subscriptions, healthcare, shopping, income, transfers, refunds, unknown.

George: UTF-16 little-endian BOM, comma delimiter, quoted fields, 13 exact header columns, DD.MM.YYYY dates, Austrian amount format. Includes missing booking details, missing partner IBANs and embedded punctuation.

Raiffeisen: UTF-8 BOM, semicolon delimiter, no header, six columns, DD.MM.YYYY dates, decimal comma without grouping, a timestamp with milliseconds separated by a colon. Merchant details are embedded in German transaction text. The exact meaning of the secondary date and timestamp remains unverified. Keep them separate without inventing timezone data.

### March rent correction

Both housing samples originally placed the `Miete März` payment in January. The George booking date is now 03.03.2026. The Raiffeisen primary date, secondary date and timestamp date are now 04.03.2026. The day numbers, amounts and time of day are unchanged. This fixture-only correction keeps the January, February and March rent sequence coherent.

## Coordinated monthly scenarios

Both monthly statements represent September 2026 and contain 21 records each.

- George pays rent (1,100.00 EUR), household insurance (24.00 EUR), pet food (64.00 EUR), internet (36.00 EUR) and other purchases.
- Raiffeisen pays electricity (90.00 EUR), pet insurance (40.00 EUR), veterinary expenses (138.00 EUR), and other purchases.
- George's 80.00 EUR Amazon payment on September 5 is intended for Robin, requiring a manual full allocation to Robin; the September 15 partial refund of 20.00 EUR belongs to that purchase. George's September 9 Amazon order is personal to Alex.
- The September 16 transfer of 75.00 EUR appears as an outgoing payment from Robin and an incoming payment for Alex, with a matching synthetic purpose. It is an August settlement, not September spending.
- Both statements include salary, personal savings transfers, high-value unknown expenses, tiny purchases, and repeated grocery purchases on the same day. Identical George rows are deliberately legitimate distinct transactions; do not deduplicate them merely by date, description and amount.
- The Raiffeisen September 15 IKEA refund is intentionally unlinked to a purchase in this month; a future reviewer can reconcile it to an earlier payment if available. Do not silently classify every incoming payment as income.
- These scenario annotations are not classification rules. Do not calculate a final settlement without explicit allocation and relevance choices.

Never replace these files with private exports. Keep real data, local databases, secrets and backups out of source control and production build contexts.

## Validation and extension

The 34 files contain 204 synthetic rows. Each bank contributes 81 independent scenario rows and 21 monthly statement rows. Both formats use signed EUR amounts with two decimal places. George uses a decimal comma and periods for thousands. The Raiffeisen columns are primary date, description, secondary date, amount, currency and source timestamp (`DD.MM.YYYY HH:MM:SS:mmm`).

From `backend/`, run `uv run pytest tests/test_bank_fixtures.py` after installing the locked development dependencies. The regular pytest CI job runs these checks too. Validation uses local files only and requires no server or database. It checks export structure and selected scenario facts. Separate parser and SQLite tests exercise the backend import service. Upload screens and reconciliation are still planned.

To extend the collection, create fictional data independently and review every field, including free text and references. Never copy or redact a private export for use here. Preserve the bank encoding, BOM, quoting and line endings. Document which scenarios are independent or coordinated, update the explicit test inventory and counts, and add an exact root-relative exception in `.gitignore` for each reviewed CSV. Check the staged paths and run the suite. Keep ZIP archives and fixtures out of Docker builds.
