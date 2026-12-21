import json
from codecs import BOM_UTF16_LE
from hashlib import sha256

from togetherly.models import BankProvider, normalize_iban

from .base import (
    DEFAULT_LIMITS,
    ImportLimits,
    ParsedRecord,
    ParsedStatement,
    StatementError,
)
from .normalization import csv_rows, parse_amount, parse_date

HEADERS = (
    "Eigener Kontoname",
    "Eigene IBAN",
    "Buchungsdatum",
    "Partnername",
    "Partner IBAN",
    "BIC/SWIFT",
    "Partner Kontonummer",
    "Bankleitzahl",
    "Betrag",
    "Währung",
    "Buchungs-Details",
    "Empfänger-Überprüfung",
    "Diese IBAN ist registriert auf",
)


def validate_headers(headers: list[str]) -> None:
    if len(headers) != len(set(headers)):
        raise StatementError("duplicate_header", 1)
    if not set(headers).intersection(HEADERS):
        raise StatementError("unsupported_format", 1)
    if set(HEADERS) - set(headers):
        raise StatementError("missing_columns", 1)
    if len(headers) != len(HEADERS):
        raise StatementError("invalid_csv", 1)


def source_account(row: dict[str, str], number: int) -> tuple[str, str]:
    name = row["Eigener Kontoname"]
    if not name.strip():
        raise StatementError("invalid_source_account", number, "source_account_name")
    try:
        return name, normalize_iban(row["Eigene IBAN"])
    except ValueError:
        raise StatementError("invalid_source_account", number, "source_iban") from None


def routing_metadata_hash(row: dict[str, str]) -> str:
    """Hash even empty fields so missing historical metadata remains distinguishable."""
    fields = [
        "george-routing-v1",
        "".join(row["Partner Kontonummer"].split()),
        "".join(row["Bankleitzahl"].split()),
        "".join(row["BIC/SWIFT"].split()).upper(),
    ]
    canonical = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


class GeorgeCSVImporter:
    provider = BankProvider.GEORGE

    def parse(
        self, content: bytes, *, limits: ImportLimits = DEFAULT_LIMITS
    ) -> ParsedStatement:
        rows = csv_rows(
            content,
            bom=BOM_UTF16_LE,
            encoding="utf-16-le",
            delimiter=",",
            limits=limits,
            header=True,
        )
        _, headers = next(rows)
        validate_headers(headers)
        identity = None
        records = []
        for number, fields in rows:
            if len(fields) != len(headers):
                raise StatementError("invalid_csv", number)
            row = dict(zip(headers, fields, strict=True))
            current = source_account(row, number)
            if identity is not None and current != identity:
                raise StatementError("inconsistent_source_account", number)
            identity = current
            records.append(
                ParsedRecord(
                    booking_date=parse_date(
                        row["Buchungsdatum"], number, "booking_date"
                    ),
                    amount_minor=parse_amount(
                        row["Betrag"], row["Währung"], number, allow_grouping=True
                    ),
                    currency=row["Währung"],
                    description=row["Buchungs-Details"],
                    source_metadata_hash=routing_metadata_hash(row),
                    counterparty_name=row["Partnername"] or None,
                    counterparty_iban=row["Partner IBAN"] or None,
                )
            )
        if identity is None:
            raise StatementError("empty_file")
        return ParsedStatement(self.provider, tuple(records), *identity)
