from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .money import validate_currency
from .validation import as_utc, utc_now, validate_ids, validate_non_empty_text


@dataclass(frozen=True, kw_only=True)
class User:
    display_name: str
    preferred_locale: str = "en"

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        object.__setattr__(self, "updated_at", as_utc(self.updated_at))
        validate_ids(self.id)
        validate_non_empty_text(self.display_name)
        if self.preferred_locale not in ("en", "de-AT"):
            raise ValueError("Unsupported locale")


@dataclass(frozen=True, kw_only=True)
class Household:
    name: str
    default_currency: str = "EUR"
    timezone: str = "Europe/Vienna"

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        object.__setattr__(self, "updated_at", as_utc(self.updated_at))
        validate_ids(self.id)
        validate_non_empty_text(self.name)
        validate_currency(self.default_currency)
        validate_non_empty_text(self.timezone)
        try:
            ZoneInfo(self.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Invalid household timezone") from None


@dataclass(frozen=True, kw_only=True)
class HouseholdMember:
    household_id: UUID
    user_id: UUID

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        validate_ids(self.id, self.household_id, self.user_id)
