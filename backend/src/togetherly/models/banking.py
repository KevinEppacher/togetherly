import re
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from .money import validate_currency
from .validation import as_utc, utc_now, validate_ids, validate_non_empty_text


class BankProvider(StrEnum):
    GEORGE = "george"
    RAIFFEISEN = "raiffeisen"


def validate_provider(provider: BankProvider) -> None:
    if type(provider) is not BankProvider:
        raise ValueError("Unsupported bank provider")


def normalize_iban(value: str) -> str:
    validate_non_empty_text(value)
    compact = "".join(value.split())
    if not compact.isascii() or not compact.isalnum():
        raise ValueError("Invalid IBAN characters")
    return compact.upper()


@dataclass(frozen=True, kw_only=True)
class BankAccount:
    household_id: UUID
    owner_id: UUID
    display_name: str
    bank_provider: BankProvider
    iban: str | None = None
    currency: str = "EUR"
    is_active: bool = True

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        object.__setattr__(self, "updated_at", as_utc(self.updated_at))
        validate_non_empty_text(self.display_name)
        validate_ids(self.id, self.household_id, self.owner_id)
        validate_currency(self.currency)
        validate_provider(self.bank_provider)
        if type(self.is_active) is not bool:
            raise ValueError("Expected boolean archive status")
        if self.iban is not None:
            object.__setattr__(self, "iban", normalize_iban(self.iban))


@dataclass(frozen=True, kw_only=True)
class ImportBatch:
    account_id: UUID
    bank_provider: BankProvider
    file_sha256: str
    coverage_start: date | None = None
    coverage_end: date | None = None
    imported_at: datetime = field(default_factory=utc_now)

    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        validate_ids(self.id, self.account_id)
        if (self.coverage_start is not None or self.coverage_end is not None) and (
            type(self.coverage_start) is not date
            or type(self.coverage_end) is not date
            or self.coverage_start > self.coverage_end
        ):
            raise ValueError("Invalid complete coverage")
        validate_provider(self.bank_provider)
        object.__setattr__(self, "imported_at", as_utc(self.imported_at))
        if not isinstance(self.file_sha256, str) or not re.fullmatch(
            "[a-fA-F0-9]{64}", self.file_sha256
        ):
            raise ValueError("Invalid SHA-256 digest")
        object.__setattr__(self, "file_sha256", self.file_sha256.lower())
