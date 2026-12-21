from codecs import BOM_UTF8, BOM_UTF16_LE
from dataclasses import replace
from datetime import date, datetime

import pytest
from bank_samples import ALEX, ROBIN, elba, example, george, george_row

from togetherly.importers import (
    GeorgeCSVImporter,
    ImportLimits,
    RaiffeisenCSVImporter,
    StatementError,
    detect_provider,
    parse_statement,
)
from togetherly.importers.deduplication import fingerprint
from togetherly.importers.george import HEADERS
from togetherly.models import BankProvider


@pytest.mark.parametrize(
    ("scenario", "george_minor", "elba_minor"),
    [
        ("housing", -112550, -112550),
        ("utilities", -7235, -7270),
        ("insurance", -2280, -2315),
        ("groceries", -420, -455),
        ("household", -14890, -14925),
        ("pets", -7995, -8030),
        ("mobility", -5460, -5495),
        ("leisure", -2300, -2335),
        ("restaurants", -390, -425),
        ("subscriptions", -3590, -3625),
        ("healthcare", -840, -875),
        ("shopping", -8990, -9025),
        ("income", 245000, 245000),
        ("transfers", -10000, -10000),
        ("refunds", 2995, 3030),
        ("unknown", -18500, -18535),
        ("monthly_statement", 250000, 220000),
    ],
)
def test_all_scenarios(scenario, george_minor, elba_minor):
    expected_count = {"groceries": 6, "monthly_statement": 21}.get(scenario, 5)
    for importer, amount in [
        (GeorgeCSVImporter(), george_minor),
        (RaiffeisenCSVImporter(), elba_minor),
    ]:
        content = example(importer.provider.value, scenario)
        assert detect_provider(content) == importer.provider
        statement = importer.parse(content)
        assert statement.provider == importer.provider
        assert len(statement.records) == expected_count
        assert statement.records[0].amount_minor == amount
        assert all(record.currency == "EUR" for record in statement.records)


def test_george_metadata_blank_details_and_counterparty():
    statement = parse_statement(example("george"), BankProvider.GEORGE)
    assert statement.source_account_name == "Synthetic Alex"
    assert statement.source_iban == ALEX
    purchase = statement.records[4]
    assert purchase.booking_date == date(2026, 9, 5)
    assert purchase.description == ""
    assert purchase.amount_minor == -8000
    assert purchase.counterparty_name == "AMAZON MARKETPLACE"
    assert (
        purchase.counterparty_iban
        is purchase.source_timestamp
        is purchase.secondary_date
        is purchase.source_reference
        is None
    )
    assert statement.records[15].counterparty_iban == ROBIN
    assert statement.records[10] == statement.records[11]


def test_original_text_and_normalized_source_iban():
    description = '  Küche, "Bad"; Öl\r\n  '
    row = george_row(description, iban="at00 0000 0000 0000 0001")
    statement = parse_statement(george(row, george_row()))
    assert statement.source_iban == ALEX
    assert statement.records[0].description == description
    assert statement.records[0].counterparty_name is None


def test_elba_unverified_fields_and_quoted_description():
    statement = parse_statement(example("raiffeisen", "household"))
    assert statement.source_iban is statement.source_account_name is None
    payment = statement.records[3]
    assert payment.booking_date == date(2026, 4, 10)
    assert (
        payment.description
        == "Empfänger: Synthetic Home Service Verwendungszweck: Reinigung; Küche, Bad"
    )
    assert payment.source_timestamp == datetime(2026, 4, 10, 9, 3, 0, 3000)
    assert statement.records[0].secondary_date == date(2026, 4, 8)
    assert (
        statement.records[0].counterparty_name
        is statement.records[0].counterparty_iban
        is None
    )
    assert statement.records[0].source_reference is None


@pytest.mark.parametrize(("bank", "day"), [("george", 3), ("raiffeisen", 4)])
def test_recurring_rent_is_in_march(bank, day):
    payment = parse_statement(example(bank, "housing")).records[3]
    assert "Miete März" in payment.description
    assert payment.booking_date == date(2026, 3, day)


@pytest.mark.parametrize(
    ("george_amount", "elba_amount", "minor"),
    [
        ("-1.250,50", "-1250,50", -125050),
        ("2.450,00", "2450,00", 245000),
        ("+0,01", "+0,01", 1),
        ("-0,01", "-0,01", -1),
        ("92.233.720.368.547.758,07", "92233720368547758,07", 2**63 - 1),
    ],
)
def test_exact_minor_units(george_amount, elba_amount, minor):
    for content in [george(george_row(amount=george_amount)), elba(elba_amount)]:
        assert parse_statement(content).records[0].amount_minor == minor


@pytest.mark.parametrize(
    "value",
    ["", "1,2", "1,001", "1.25", "12.34,50", "NaN", "1e3", "92233720368547758,08"],
)
def test_invalid_amounts(value):
    for content in [george(george_row(amount=value)), elba(value)]:
        with pytest.raises(StatementError, match="invalid_amount"):
            parse_statement(content)


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", "empty_file"),
        (BOM_UTF8, "empty_file"),
        (BOM_UTF16_LE, "empty_file"),
        (george(), "empty_file"),
        (b"unsupported", "unsupported_encoding"),
        (BOM_UTF8 + b"\xff", "unsupported_encoding"),
        (BOM_UTF16_LE + b"x", "unsupported_encoding"),
        (BOM_UTF8 + b"not a statement", "unsupported_format"),
        (BOM_UTF8 + george(george_row()), "unsupported_encoding"),
        (BOM_UTF8 + elba(), "invalid_csv"),
        (george(george_row(), headers=HEADERS[:-1]), "missing_columns"),
        (george(george_row(), headers=(*HEADERS, HEADERS[0])), "duplicate_header"),
        (george(george_row()[:-1]), "invalid_csv"),
        (george(george_row(day="31.02.2026")), "invalid_date"),
        (george(george_row(), george_row(iban=ROBIN)), "inconsistent_source_account"),
        (george(george_row(iban="")), "invalid_source_account"),
        (
            george(george_row()).replace(
                "EUR".encode("utf-16-le"), "USD".encode("utf-16-le")
            ),
            "unsupported_currency",
        ),
        (elba().replace(b"EUR", b"USD"), "unsupported_currency"),
        (elba() + b"1;2", "invalid_csv"),
        (elba().replace(b"31.08", b"31.09"), "invalid_date"),
        (elba().replace(b"01.09", b"1.09"), "invalid_date"),
        (elba(timestamp="01.09.2026 00:01:02:12"), "invalid_timestamp"),
        (elba(timestamp="01.09.2026 24:10:21:123"), "invalid_timestamp"),
        (elba("1.250,50"), "invalid_amount"),
        (BOM_UTF8 + b"a;b;c;d;e;f", "invalid_date"),
        (BOM_UTF8 + b'01.09.2026;"unterminated', "invalid_csv"),
    ],
)
def test_detection_rejects_malformed_files(content, code):
    with pytest.raises(StatementError) as error:
        detect_provider(content)
    assert error.value.issue.code == code


def test_provider_and_limits():
    with pytest.raises(StatementError, match="provider_mismatch"):
        parse_statement(elba(), BankProvider.GEORGE)
    with pytest.raises(StatementError, match="file_too_large"):
        parse_statement(elba(), limits=ImportLimits(max_bytes=5))
    with pytest.raises(StatementError, match="record_limit"):
        parse_statement(
            george(george_row(), george_row()), limits=ImportLimits(max_records=1)
        )


def test_fingerprint_is_stable_and_sensitive_to_source_differences():
    record = parse_statement(example("george", "housing")).records[0]
    key = fingerprint(BankProvider.GEORGE, record)
    assert key == "5c536ce75d363ad2742392b5d33bdd5851f120472774f6e44cd7e3d6e49c89c7"
    assert fingerprint(BankProvider.RAIFFEISEN, record) != key
    for changed in [
        replace(record, currency="USD"),
        replace(record, description=record.description + " "),
        replace(record, amount_minor=-record.amount_minor),
        replace(record, source_reference="synthetic"),
    ]:
        assert fingerprint(BankProvider.GEORGE, changed) != key


@pytest.mark.parametrize(
    "changed",
    [
        {"partner_account": "654321"},
        {"routing_code": "002"},
        {"bic": "SYNTH002"},
        {"partner_account": "0123456"},
    ],
)
def test_george_routing_changes_distinguish_otherwise_identical_payments(changed):
    routing = {"partner_account": "123456", "routing_code": "001", "bic": "SYNTH001"}
    original, modified = parse_statement(
        george(george_row("", **routing), george_row("", **(routing | changed)))
    ).records
    assert original.description == modified.description == ""
    assert original.source_metadata_hash != modified.source_metadata_hash
    assert (
        replace(original, source_metadata_hash=modified.source_metadata_hash)
        == modified
    )
    assert fingerprint(BankProvider.GEORGE, original) != fingerprint(
        BankProvider.GEORGE, modified
    )


def test_routing_fields_have_unambiguous_boundaries():
    first, second = parse_statement(
        george(
            george_row(partner_account="12", routing_code="345"),
            george_row(partner_account="123", routing_code="45"),
        )
    ).records
    assert first.source_metadata_hash != second.source_metadata_hash


def test_george_metadata_ignores_export_format_order_and_verification_fields():
    description = "  Original, details  "
    row = george_row(
        description, partner_account="00123", routing_code="045", bic="SYNTH001"
    )
    original = parse_statement(george(row, george_row())).records[0]
    variant = george_row(
        description, partner_account=" 00 123 ", routing_code="04 5", bic=" synth001 "
    )
    variant[-2:] = ["Changed verification", "Changed registration"]
    text = george(george_row(), variant).decode("utf-16")
    text = text.replace("\r\n", "\n").replace('"Synthetic Alex"', "Synthetic Alex")
    reordered = parse_statement(BOM_UTF16_LE + text.encode("utf-16-le")).records[1]
    assert original == reordered
    assert reordered.description == description
    assert original.source_metadata_hash is not None
    assert original.source_metadata_hash not in repr(original)


def test_observed_empty_george_routing_is_distinct_from_unavailable_metadata():
    empty = parse_statement(george(george_row())).records[0]
    assert empty.source_metadata_hash is not None
    assert parse_statement(elba()).records[0].source_metadata_hash is None
    with pytest.raises(ValueError, match="metadata hash"):
        replace(empty, source_metadata_hash="invalid")
