"""Validate only the reviewed synthetic CSVs. No application services are required."""

import csv
import re
from codecs import BOM_UTF8, BOM_UTF16_LE
from datetime import datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SCENARIOS = (
    "housing",
    "utilities",
    "insurance",
    "groceries",
    "household",
    "pets",
    "mobility",
    "leisure",
    "restaurants",
    "subscriptions",
    "healthcare",
    "shopping",
    "income",
    "transfers",
    "refunds",
    "unknown",
    "monthly_statement",
)
GEORGE_HEADERS = [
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
]
GEORGE_ACCOUNT = ["Synthetic Alex", "AT000000000000000001"]
ROBIN_IBAN = "AT000000000000000002"
DATE_FORMAT = "%d.%m.%Y"
TIMESTAMP_FORMAT = "%d.%m.%Y %H:%M:%S:%f"
GEORGE_AMOUNT = re.compile(r"[+-]?[0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2}")
RAIFFEISEN_AMOUNT = re.compile(r"[+-]?[0-9]+,[0-9]{2}")


def read_fixture(bank: str, scenario: str) -> list[list[str]]:
    path = EXAMPLES / bank / f"{scenario}.csv"
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    if bank == "george":
        assert raw.startswith(BOM_UTF16_LE)
        text = raw[len(BOM_UTF16_LE) :].decode("utf-16-le")
        rows = list(csv.reader(StringIO(text, newline=""), delimiter=",", strict=True))
        quoted = StringIO(newline="")
        csv.writer(quoted, quoting=csv.QUOTE_ALL).writerows(rows)
        assert quoted.getvalue().splitlines() == text.splitlines()
        assert rows and rows[0] == GEORGE_HEADERS
        rows = rows[1:]
    else:
        assert raw.startswith(BOM_UTF8)
        text = raw.decode("utf-8-sig")
        rows = list(csv.reader(StringIO(text, newline=""), delimiter=";", strict=True))
    assert rows, f"No records in {path.name}"
    return rows


def validate_date(value: str) -> None:
    assert datetime.strptime(value, DATE_FORMAT).strftime(DATE_FORMAT) == value


def validate_timestamp(value: str) -> None:
    timestamp = datetime.strptime(value, TIMESTAMP_FORMAT)
    assert timestamp.strftime(TIMESTAMP_FORMAT)[:-3] == value


def exact_amount(value: str, pattern: re.Pattern[str]) -> Decimal:
    assert pattern.fullmatch(value)
    return Decimal(value.replace(".", "").replace(",", "."))


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_george_export(scenario: str) -> None:
    for row in read_fixture("george", scenario):
        assert len(row) == len(GEORGE_HEADERS)
        assert row[:2] == GEORGE_ACCOUNT
        assert row[4] in ("", ROBIN_IBAN)
        validate_date(row[2])
        exact_amount(row[8], GEORGE_AMOUNT)
        assert row[9] == "EUR"


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_raiffeisen_export_has_only_data_rows(scenario: str) -> None:
    for row in read_fixture("raiffeisen", scenario):
        assert len(row) == 6
        primary_date, _, secondary_date, amount, currency, source_timestamp = row
        validate_date(primary_date)
        validate_date(secondary_date)
        exact_amount(amount, RAIFFEISEN_AMOUNT)
        assert currency == "EUR"
        validate_timestamp(source_timestamp)


@pytest.mark.parametrize("bank", ["george", "raiffeisen"])
def test_independent_scenarios_and_monthly_statement_sizes(bank: str) -> None:
    counts = {scenario: len(read_fixture(bank, scenario)) for scenario in SCENARIOS}
    assert counts.pop("monthly_statement") == 21
    assert sum(counts.values()) == 81


def test_special_characters_and_embedded_delimiters() -> None:
    punctuation = "Reinigung; Küche, Bad"
    assert any(row[10] == punctuation for row in read_fixture("george", "household"))
    assert any(punctuation in row[1] for row in read_fixture("raiffeisen", "household"))
    assert any(
        '"Luna"' in row[1] for row in read_fixture("raiffeisen", "monthly_statement")
    )


def test_george_monthly_examples() -> None:
    rows = read_fixture("george", "monthly_statement")
    assert all(row[2].endswith(".09.2026") for row in rows)
    assert any(row[10] == "" for row in rows)
    repeated = [row for row in rows if row[2] == "11.09.2026" and row[8] == "-4,20"]
    assert len(repeated) == 2 and repeated[0] == repeated[1]
    payments = [(row[2], row[3], exact_amount(row[8], GEORGE_AMOUNT)) for row in rows]
    assert (
        "02.09.2026",
        "Synthetic Property Services",
        Decimal("-1100.00"),
    ) in payments
    assert ("05.09.2026", "AMAZON MARKETPLACE", Decimal("-80.00")) in payments
    assert ("15.09.2026", "AMAZON MARKETPLACE", Decimal("20.00")) in payments


def test_raiffeisen_monthly_examples() -> None:
    rows = read_fixture("raiffeisen", "monthly_statement")
    assert all(row[0].endswith(".09.2026") for row in rows)
    assert any(row[0] != row[2] for row in rows)
    repeated = [row for row in rows if row[0] == "11.09.2026" and row[3] == "-4,20"]
    assert len(repeated) == 2
    assert repeated[0][:5] == repeated[1][:5]
    assert repeated[0][5] != repeated[1][5]
    assert any(
        row[0] == "15.09.2026"
        and "IKEA ÖSTERREICH" in row[1]
        and exact_amount(row[3], RAIFFEISEN_AMOUNT) == Decimal("18.00")
        for row in rows
    )


def test_september_statements_show_opposite_sides_of_august_transfer() -> None:
    purpose = "Ausgleich August SYNTH-SET-01"
    george = read_fixture("george", "monthly_statement")
    raiffeisen = read_fixture("raiffeisen", "monthly_statement")
    [incoming] = [row for row in george if row[10] == purpose]
    [outgoing] = [row for row in raiffeisen if purpose in row[1]]
    assert incoming[2] == outgoing[0] == "16.09.2026"
    assert incoming[3:5] == ["Synthetic Robin", ROBIN_IBAN]
    assert all(identifier in outgoing[1] for identifier in GEORGE_ACCOUNT)
    assert exact_amount(incoming[8], GEORGE_AMOUNT) == Decimal("75.00")
    assert exact_amount(outgoing[3], RAIFFEISEN_AMOUNT) == Decimal("-75.00")
