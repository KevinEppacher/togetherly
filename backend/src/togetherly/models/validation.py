import re
from datetime import UTC, datetime
from uuid import UUID


def utc_now() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Expected aware application timestamp")
    return value.astimezone(UTC)


def validate_ids(*ids: UUID) -> None:
    if any(not isinstance(value, UUID) for value in ids):
        raise ValueError("Invalid identifier")


def validate_non_empty_text(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Required text must be nonempty")


def validate_source_metadata_hash(value: str | None) -> None:
    if value is not None and (
        not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
    ):
        raise ValueError("Invalid source metadata hash")
