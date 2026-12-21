from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID, uuid4

from .money import validate_currency, validate_minor
from .validation import as_utc, utc_now, validate_ids, validate_source_metadata_hash


@dataclass(frozen=True, kw_only=True)
class Transaction:
    account_id: UUID
    import_batch_id: UUID
    booking_date: date
    amount_minor: int
    currency: str
    description: str
    secondary_date: date | None = None
    value_date: date | None = None
    source_timestamp: datetime | None = None
    counterparty_name: str | None = None
    counterparty_iban: str | None = None
    source_reference: str | None = None
    source_metadata_hash: str | None = field(default=None, repr=False)
    category_id: UUID | None = None

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        validate_ids(self.id, self.account_id, self.import_batch_id)
        if self.category_id is not None:
            validate_ids(self.category_id)
        validate_currency(self.currency)
        validate_minor(self.amount_minor)
        validate_source_metadata_hash(self.source_metadata_hash)
        if not isinstance(self.description, str):
            raise ValueError("Expected transaction description text")  # noqa: TRY004
        if type(self.booking_date) is not date or any(
            value is not None and type(value) is not date
            for value in (self.value_date, self.secondary_date)
        ):
            raise ValueError("Expected calendar date")
        if self.source_timestamp is not None and not isinstance(
            self.source_timestamp, datetime
        ):
            raise ValueError("Invalid source timestamp")
        for text in (
            self.counterparty_name,
            self.counterparty_iban,
            self.source_reference,
        ):
            if text is not None and not isinstance(text, str):
                raise ValueError("Expected optional bank text")
