import csv
import re
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from io import StringIO

from togetherly.models.money import to_minor_units, validate_currency

from .base import ImportLimits, StatementError

DATE = "%d.%m.%Y"
TIMESTAMP = "%d.%m.%Y %H:%M:%S:%f"
UNGROUPED = re.compile(r"[+-]?[0-9]+,[0-9]{2}")
GROUPED = re.compile(r"[+-]?[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{2}")


def validate_size(content: bytes, limits: ImportLimits) -> None:
    if not content:
        raise StatementError("empty_file")
    if len(content) > limits.max_bytes:
        raise StatementError("file_too_large")


def csv_rows(
    content: bytes,
    *,
    bom: bytes,
    encoding: str,
    delimiter: str,
    limits: ImportLimits,
    header: bool = False,
) -> Iterator[tuple[int, list[str]]]:
    validate_size(content, limits)
    if not content.startswith(bom):
        raise StatementError("unsupported_encoding")
    try:
        text = content[len(bom) :].decode(encoding)
    except UnicodeDecodeError:
        raise StatementError("unsupported_encoding") from None
    if "\x00" in text or text.startswith("\ufeff"):
        raise StatementError("invalid_csv")
    reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
    number = 0
    try:
        for number, row in enumerate(reader, 1):
            if number > limits.max_records + int(header):
                raise StatementError("record_limit", number)
            yield number, row
    except csv.Error:
        raise StatementError("invalid_csv", number + 1) from None
    if number <= int(header):
        raise StatementError("empty_file")


def parse_date(value: str, record: int, field: str) -> date:
    try:
        parsed = datetime.strptime(value, DATE).date()
    except ValueError:
        raise StatementError("invalid_date", record, field) from None
    if parsed.strftime(DATE) != value:
        raise StatementError("invalid_date", record, field)
    return parsed


def parse_timestamp(value: str, record: int) -> datetime:
    try:
        parsed = datetime.strptime(value, TIMESTAMP)
    except ValueError:
        raise StatementError("invalid_timestamp", record, "source_timestamp") from None
    if parsed.strftime(TIMESTAMP)[:-3] != value:
        raise StatementError("invalid_timestamp", record, "source_timestamp")
    return parsed


def parse_amount(
    value: str, currency: str, record: int, *, allow_grouping: bool = False
) -> int:
    try:
        validate_currency(currency)
    except ValueError:
        raise StatementError("unsupported_currency", record, "currency") from None
    if not (
        UNGROUPED.fullmatch(value) or (allow_grouping and GROUPED.fullmatch(value))
    ):
        raise StatementError("invalid_amount", record, "amount")
    try:
        return to_minor_units(Decimal(value.replace(".", "").replace(",", ".")))
    except ValueError:
        raise StatementError("invalid_amount", record, "amount") from None
