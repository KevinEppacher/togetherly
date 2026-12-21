"""Match occurrences only inside one account and explicitly complete booking days."""

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from hashlib import sha256

from togetherly.models import BankProvider, Transaction

from .base import ParsedRecord, ParsedStatement


@dataclass(frozen=True)
class CompleteCoverage:
    start: date
    end: date

    def includes(self, first: date, last: date) -> bool:
        return (
            type(self.start) is date
            and type(self.end) is date
            and self.start <= first <= last <= self.end
        )


@dataclass(frozen=True)
class MatchResult:
    additions: tuple[ParsedRecord, ...] = ()
    duplicates: int = 0
    ambiguous: int = 0
    missing: int = 0
    issue: str | None = None


def fingerprint(provider: BankProvider, record: ParsedRecord | Transaction) -> str:
    fields = [
        "v2",
        provider.value,
        record.booking_date.isoformat(),
        record.secondary_date.isoformat() if record.secondary_date else None,
        record.amount_minor,
        record.currency,
        record.description,
        record.counterparty_name,
        record.counterparty_iban,
        record.source_timestamp.isoformat() if record.source_timestamp else None,
        record.source_reference,
        record.source_metadata_hash,
    ]
    canonical = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def match_partial(
    records: tuple[ParsedRecord, ...], previous_ranges: Iterable[tuple[date, date]]
) -> MatchResult:
    """Sweep sorted ranges once, counting each incoming day at most once."""
    counts = Counter(record.booking_date for record in records)
    days = iter(sorted(counts))
    current = next(days, None)
    ambiguous = 0
    for start, end in previous_ranges:
        while current is not None and current <= end:
            if current >= start:
                ambiguous += counts[current]
            current = next(days, None)
        if current is None:
            break
    if ambiguous:
        return MatchResult(issue="ambiguous_overlap", ambiguous=ambiguous)
    return MatchResult(additions=records)


def match_complete(
    statement: ParsedStatement, history: Iterable[tuple[Transaction, bool]]
) -> MatchResult:
    """Subtract historical occurrences from this file, including omitted days."""
    uncertain: set[date] = set()
    keys = [fingerprint(statement.provider, record) for record in statement.records]
    available = Counter(keys)
    missing = 0
    for transaction, was_complete in history:
        day = transaction.booking_date
        if not was_complete or (
            statement.provider == BankProvider.GEORGE
            and transaction.source_metadata_hash is None
        ):
            uncertain.add(day)
            continue
        key = fingerprint(statement.provider, transaction)
        if available[key]:
            available[key] -= 1
        else:
            missing += 1
            uncertain.add(day)

    if uncertain:
        return MatchResult(
            issue="conflicting_snapshot" if missing else "ambiguous_overlap",
            ambiguous=sum(
                record.booking_date in uncertain for record in statement.records
            ),
            missing=missing,
        )

    additions = []
    for key, record in zip(keys, statement.records, strict=True):
        if available[key]:
            additions.append(record)
            available[key] -= 1
    return MatchResult(tuple(additions), len(keys) - len(additions))
