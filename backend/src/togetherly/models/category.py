import re
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from .validation import as_utc, utc_now, validate_ids, validate_non_empty_text


def category_key(name: str) -> str:
    return name.strip().casefold()


@dataclass(frozen=True, kw_only=True)
class Category:
    household_id: UUID
    name: str
    system_key: str | None = None
    is_active: bool = True

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", as_utc(self.created_at))
        object.__setattr__(self, "updated_at", as_utc(self.updated_at))
        validate_non_empty_text(self.name)
        validate_ids(self.id, self.household_id)
        if type(self.is_active) is not bool:
            raise ValueError("Expected boolean archive status")
        if self.system_key is not None and (
            not isinstance(self.system_key, str)
            or not re.fullmatch("[a-z][a-z0-9_]*", self.system_key)
        ):
            raise ValueError("Invalid category key")
