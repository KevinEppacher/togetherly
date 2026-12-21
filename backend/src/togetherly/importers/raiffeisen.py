from codecs import BOM_UTF8

from togetherly.models import BankProvider

from .base import (
    DEFAULT_LIMITS,
    ImportLimits,
    ParsedRecord,
    ParsedStatement,
    StatementError,
)
from .normalization import csv_rows, parse_amount, parse_date, parse_timestamp


class RaiffeisenCSVImporter:
    provider = BankProvider.RAIFFEISEN

    def parse(
        self, content: bytes, *, limits: ImportLimits = DEFAULT_LIMITS
    ) -> ParsedStatement:
        rows = csv_rows(
            content, bom=BOM_UTF8, encoding="utf-8", delimiter=";", limits=limits
        )
        records = []
        for number, fields in rows:
            if len(fields) != 6:
                raise StatementError(
                    "unsupported_format"
                    if number == 1 and len(fields) == 1
                    else "invalid_csv",
                    number,
                )
            primary, description, secondary, amount, currency, timestamp = fields
            records.append(
                ParsedRecord(
                    booking_date=parse_date(primary, number, "booking_date"),
                    secondary_date=parse_date(secondary, number, "secondary_date"),
                    description=description,
                    amount_minor=parse_amount(amount, currency, number),
                    currency=currency,
                    source_timestamp=parse_timestamp(timestamp, number),
                )
            )
        return ParsedStatement(self.provider, tuple(records))
