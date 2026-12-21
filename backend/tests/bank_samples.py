"""Small synthetic variations and named examples for ingestion tests."""

import csv
from codecs import BOM_UTF8, BOM_UTF16_LE
from io import StringIO
from pathlib import Path

from togetherly.importers.george import HEADERS

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ALEX = "AT000000000000000001"
ROBIN = "AT000000000000000002"


def example(bank: str, scenario: str = "monthly_statement") -> bytes:
    return (EXAMPLES / bank / f"{scenario}.csv").read_bytes()


def george_row(
    description: str = "Test",
    day: str = "01.09.2026",
    amount: str = "-4,20",
    iban: str = ALEX,
    *,
    partner_account: str = "",
    routing_code: str = "",
    bic: str = "",
) -> list[str]:
    return [
        "Synthetic Alex",
        iban,
        day,
        "",
        "",
        bic,
        partner_account,
        routing_code,
        amount,
        "EUR",
        description,
        "",
        "",
    ]


def george(*records: list[str], headers: tuple[str, ...] = HEADERS) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(headers)
    writer.writerows(records)
    return BOM_UTF16_LE + output.getvalue().encode("utf-16-le")


def elba(amount: str = "-4,20", timestamp: str = "01.09.2026 10:11:12:123") -> bytes:
    return (
        BOM_UTF8
        + f'01.09.2026;"Purpose; only";31.08.2026;{amount};EUR;{timestamp}\r\n'.encode()
    )
