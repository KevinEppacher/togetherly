from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol

from togetherly.models import BankProvider
from togetherly.models.validation import validate_source_metadata_hash


@dataclass(frozen=True)
class ImportLimits:
    max_bytes: int = 8 * 1024 * 1024
    max_records: int = 25_000


DEFAULT_LIMITS = ImportLimits()


@dataclass(frozen=True, kw_only=True)
class ParsedRecord:
    booking_date: date
    amount_minor: int
    currency: str
    description: str
    secondary_date: date | None = None
    source_timestamp: datetime | None = None
    counterparty_name: str | None = None
    counterparty_iban: str | None = None
    source_reference: str | None = None
    source_metadata_hash: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        validate_source_metadata_hash(self.source_metadata_hash)


@dataclass(frozen=True)
class ParsedStatement:
    provider: BankProvider
    records: tuple[ParsedRecord, ...]
    source_account_name: str | None = None
    source_iban: str | None = None


class BankImporter(Protocol):
    provider: BankProvider

    def parse(
        self, content: bytes, *, limits: ImportLimits = DEFAULT_LIMITS
    ) -> ParsedStatement: ...


@dataclass(frozen=True)
class ImportIssue:
    code: str
    record: int | None = None
    field: str | None = None


class StatementError(ValueError):
    """Only stable codes and source positions may cross the parser boundary."""

    def __init__(self, code: str, record: int | None = None, field: str | None = None):
        self.issue = ImportIssue(code, record, field)
        super().__init__(code)
