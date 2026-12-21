from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime
from hashlib import sha256
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from bank_samples import ALEX, ROBIN, elba, example, george, george_row
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from togetherly.importers.deduplication import CompleteCoverage
from togetherly.models import (
    BankAccount,
    BankProvider,
    Household,
    HouseholdMember,
    User,
)
from togetherly.persistence import repositories as repo
from togetherly.persistence.database import create_session_factory
from togetherly.persistence.models import BatchRow, TransactionRow
from togetherly.services.bank_import import import_statement

HOME = Household(name="Synthetic")
OWNER = User(display_name="Synthetic")
GEORGE = BankAccount(
    household_id=HOME.id,
    owner_id=OWNER.id,
    display_name="Example",
    iban=ALEX,
    bank_provider=BankProvider.GEORGE,
)
ELBA = replace(GEORGE, id=uuid4(), iban=ROBIN, bank_provider=BankProvider.RAIFFEISEN)
UNVERIFIED = replace(GEORGE, id=uuid4(), iban=None)
FIRST = date(2026, 9, 1)
SECOND = date(2026, 9, 2)
COVERAGE = CompleteCoverage(FIRST, SECOND)


@pytest.fixture
def factory(engine):
    factory = create_session_factory(engine)
    with factory.begin() as session:
        repo.create_household(session, HOME)
        repo.create_user(session, OWNER)
        repo.add_member(
            session, HouseholdMember(household_id=HOME.id, user_id=OWNER.id)
        )
        for account in [GEORGE, ELBA, UNVERIFIED]:
            repo.create_account(session, account)
    return factory


def assert_counts(factory, batches, transactions):
    with factory.begin() as session:
        assert session.scalar(select(func.count()).select_from(BatchRow)) == batches
        assert (
            session.scalar(select(func.count()).select_from(TransactionRow))
            == transactions
        )


@pytest.mark.parametrize("account", [GEORGE, ELBA])
def test_statement_round_trip_and_exact_repeat(factory, account):
    raw = example(account.bank_provider.value)
    result = import_statement(
        factory, HOME.id, account.id, raw, provider=account.bank_provider
    )
    assert result.outcome == "imported"
    assert result.total_count == result.imported_count == 21
    assert (result.first_booking_date, result.last_booking_date) == (
        FIRST,
        date(2026, 9, 28),
    )
    assert result.provider == account.bank_provider
    assert result.account_id == account.id
    with factory.begin() as session:
        batch = repo.get_batch(session, HOME.id, result.batch_id)
        assert batch.file_sha256 == sha256(raw).hexdigest()
        assert batch.account_id == account.id
        rows = repo.list_transactions(session, HOME.id, account_id=account.id)
        assert all(
            row.import_batch_id == batch.id
            and row.category_id is None
            and row.value_date is None
            for row in rows
        )
        if account == GEORGE:
            assert result.verification == "verified"
            assert rows[4].description == "" and rows[4].amount_minor == -8000
            assert rows[15].counterparty_iban == ROBIN
        else:
            assert result.verification == "unverified"
            assert result.warnings[0].code == "ownership_unverified"
            assert rows[2].secondary_date == SECOND
            assert rows[2].source_timestamp == datetime(2026, 9, 3, 9, 2, 0, 2000)
            assert rows[2].amount_minor == -7120
            assert rows[2].description.startswith("Verwendungszweck: SPAR")
    repeat = import_statement(factory, HOME.id, account.id, raw)
    assert repeat.outcome == "already_imported"
    assert repeat.batch_id == result.batch_id
    assert repeat.duplicate_count == 21 and repeat.imported_count == 0
    assert_counts(factory, 1, 21)


def test_same_bytes_are_scoped_to_account_and_do_not_change_identity(factory):
    raw = george(george_row())
    for account in [GEORGE, UNVERIFIED]:
        result = import_statement(factory, HOME.id, account.id, raw)
        assert result.imported_count == 1
    assert result.verification == "unverified"
    with factory.begin() as session:
        assert repo.get_account(session, HOME.id, UNVERIFIED.id).iban is None
    assert_counts(factory, 2, 2)


def test_account_validation(factory):
    raw = george(george_row())
    for household, account, content, code in [
        (uuid4(), GEORGE.id, raw, "account_mismatch"),
        (HOME.id, uuid4(), raw, "account_mismatch"),
        (HOME.id, ELBA.id, raw, "provider_mismatch"),
        (HOME.id, GEORGE.id, george(george_row(iban=ROBIN)), "account_mismatch"),
    ]:
        result = import_statement(factory, household, account, content)
        assert result.outcome == "rejected" and result.errors[0].code == code
    with factory.begin() as session:
        repo.archive_account(session, HOME.id, GEORGE.id)
    assert (
        import_statement(factory, HOME.id, GEORGE.id, raw).errors[0].code
        == "inactive_account"
    )
    assert_counts(factory, 0, 0)


def test_fully_covered_overlap_uses_multiplicity_and_retains_batch_coverage(factory):
    payment = george_row(partner_account="00123", routing_code="045", bic="SYNTH001")
    original = george(payment, payment)
    first = import_statement(
        factory, HOME.id, GEORGE.id, original, coverage=CompleteCoverage(FIRST, FIRST)
    )
    assert first.imported_count == 2
    expanded = george(payment, payment, payment, george_row(day="02.09.2026"))
    result = import_statement(factory, HOME.id, GEORGE.id, expanded, coverage=COVERAGE)
    assert (result.imported_count, result.duplicate_count) == (2, 2)
    with factory.begin() as session:
        batch = repo.get_batch(session, HOME.id, result.batch_id)
        assert (batch.coverage_start, batch.coverage_end) == (FIRST, SECOND)
        assert len(repo.list_transactions(session, HOME.id, end=FIRST)) == 3
    equivalent = george(george_row(day="02.09.2026"), payment, payment, payment)
    reordered = import_statement(
        factory, HOME.id, GEORGE.id, equivalent, coverage=COVERAGE
    )
    assert reordered.imported_count == 0 and reordered.duplicate_count == 4
    assert_counts(factory, 3, 4)


@pytest.mark.parametrize(
    ("prior", "current"), [(None, None), (None, COVERAGE), (COVERAGE, None)]
)
def test_uncertain_overlap_blocks_entire_file(factory, prior, current):
    import_statement(factory, HOME.id, GEORGE.id, george(george_row()), coverage=prior)
    new = george(george_row(), george_row(day="02.09.2026"))
    result = import_statement(factory, HOME.id, GEORGE.id, new, coverage=current)
    assert result.outcome == "review_required"
    assert result.warnings[-1].code == "ambiguous_overlap"
    assert result.ambiguous_count >= 1 and result.imported_count == 0
    assert result.batch_id is None
    assert_counts(factory, 1, 1)


def test_unknown_coverage_does_not_infer_missing_days(factory):
    raw = george(george_row(), george_row(day="03.09.2026"))
    import_statement(factory, HOME.id, GEORGE.id, raw)
    result = import_statement(
        factory, HOME.id, GEORGE.id, george(george_row(day="02.09.2026"))
    )
    assert result.imported_count == 1
    assert_counts(factory, 2, 3)


def test_partial_file_on_previously_empty_complete_day_needs_review(factory):
    import_statement(
        factory, HOME.id, GEORGE.id, george(george_row()), coverage=COVERAGE
    )
    result = import_statement(
        factory, HOME.id, GEORGE.id, george(george_row(day="02.09.2026"))
    )
    assert result.outcome == "review_required"
    assert_counts(factory, 1, 1)


@pytest.mark.parametrize(
    "replacement",
    [george_row(), george_row("Changed"), george_row(day="02.09.2026")],
    ids=["fewer", "changed", "omitted-day"],
)
def test_conflicting_snapshots_preserve_history(factory, replacement):
    raw = george(george_row(), george_row())
    import_statement(factory, HOME.id, GEORGE.id, raw, coverage=COVERAGE)
    result = import_statement(
        factory, HOME.id, GEORGE.id, george(replacement), coverage=COVERAGE
    )
    assert result.outcome == "review_required"
    assert result.warnings[-1].code == "conflicting_snapshot"
    assert result.imported_count == 0 and result.missing_count >= 1
    assert_counts(factory, 1, 2)


def test_elba_timestamp_change_requires_review(factory):
    import_statement(factory, HOME.id, ELBA.id, elba(), coverage=COVERAGE)
    changed = elba(timestamp="01.09.2026 10:11:12:124")
    result = import_statement(factory, HOME.id, ELBA.id, changed, coverage=COVERAGE)
    assert result.outcome == "review_required"
    assert_counts(factory, 1, 1)


@pytest.mark.parametrize(
    "coverage", [CompleteCoverage(SECOND, FIRST), CompleteCoverage(SECOND, SECOND)]
)
def test_invalid_coverage(factory, coverage):
    result = import_statement(factory, HOME.id, ELBA.id, elba(), coverage=coverage)
    assert result.errors[0].code == "invalid_coverage"
    assert_counts(factory, 0, 0)


def test_invalid_second_row_has_safe_error_and_no_writes(factory):
    raw = george(
        george_row(), george_row("sensitive-example", amount="sensitive-value")
    )
    result = import_statement(factory, HOME.id, GEORGE.id, raw)
    assert result.outcome == "rejected" and result.invalid_count == 1
    assert result.errors[0].record == 3 and result.errors[0].field == "amount"
    assert "sensitive" not in repr(result.errors) and ALEX not in repr(result.errors)
    assert_counts(factory, 0, 0)


def test_persistence_failure_rolls_back_even_after_insert(factory, monkeypatch):
    save = repo.add_transactions

    def fail_after_write(*args):
        save(*args)
        raise SQLAlchemyError("private-example")

    monkeypatch.setattr(repo, "add_transactions", fail_after_write)
    result = import_statement(factory, HOME.id, ELBA.id, elba())
    assert result.errors[0].code == "persistence_failure"
    assert result.imported_count == 0 and "private-example" not in repr(result)
    assert_counts(factory, 0, 0)


@pytest.mark.parametrize("identical", [True, False])
def test_concurrent_imports_serialize_before_matching(factory, identical):
    barrier = Barrier(2)

    def submit(content):
        barrier.wait(timeout=5)
        return import_statement(factory, HOME.id, GEORGE.id, content, coverage=COVERAGE)

    raw = george(george_row(), george_row())
    alternate = (
        raw
        if identical
        else raw.replace("\r\n".encode("utf-16-le"), "\n".encode("utf-16-le"))
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, [raw, alternate]))
    assert sorted(result.imported_count for result in results) == [0, 2]
    assert sorted(result.duplicate_count for result in results) == [0, 2]
    assert all(not result.errors for result in results)
    assert_counts(factory, 1 if identical else 2, 2)


def test_source_metadata_immutable(factory):
    import_statement(factory, HOME.id, ELBA.id, elba(), coverage=COVERAGE)
    for statement in [
        update(TransactionRow).values(secondary_date=None),
        update(BatchRow).values(coverage_end=FIRST),
    ]:
        with pytest.raises(IntegrityError), factory.begin() as session:
            session.execute(statement)


def test_upgrade_preserves_initial_rows_and_trigger(factory, config, engine):
    command.downgrade(config, "0001")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO import_batches (id,account_id,bank_provider,file_sha256,imported_at) VALUES (?,?,?,?,?)",
            ("a" * 32, GEORGE.id.hex, "george", "a" * 64, "2026-09-01T00:00:00+00:00"),
        )
        connection.exec_driver_sql(
            "INSERT INTO transactions (id,account_id,household_id,import_batch_id,booking_date,amount_minor,currency,description,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "b" * 32,
                GEORGE.id.hex,
                HOME.id.hex,
                "a" * 32,
                "2026-09-01",
                -420,
                "EUR",
                "Test",
                "2026-09-01T00:00:00+00:00",
            ),
        )
    command.upgrade(config, "head")
    result = import_statement(
        factory, HOME.id, GEORGE.id, george(george_row()), coverage=COVERAGE
    )
    assert result.outcome == "review_required"
    with factory.begin() as session:
        [row] = repo.list_transactions(session, HOME.id)
        assert row.amount_minor == -420 and row.secondary_date is None
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.execute(update(TransactionRow).values(description="changed"))


def test_complete_days_outside_overlap_are_independent(factory):
    first = george(george_row())
    second = george(george_row(day="02.09.2026"))
    assert (
        import_statement(
            factory, HOME.id, GEORGE.id, first, coverage=CompleteCoverage(FIRST, FIRST)
        ).imported_count
        == 1
    )
    assert (
        import_statement(
            factory,
            HOME.id,
            GEORGE.id,
            second,
            coverage=CompleteCoverage(SECOND, SECOND),
        ).imported_count
        == 1
    )
    assert_counts(factory, 2, 2)


def test_partial_history_cannot_be_upgraded_by_relabeling_same_bytes(factory):
    content = george(george_row())
    original = import_statement(factory, HOME.id, GEORGE.id, content)
    repeated = import_statement(factory, HOME.id, GEORGE.id, content, coverage=COVERAGE)
    assert repeated.outcome == "already_imported"
    with factory.begin() as session:
        assert (
            repo.get_batch(session, HOME.id, original.batch_id).coverage_start is None
        )
    changed = george(george_row("different"))
    result = import_statement(factory, HOME.id, GEORGE.id, changed, coverage=COVERAGE)
    assert result.outcome == "review_required"
    assert_counts(factory, 1, 1)


def test_wrong_selection_or_currency_rejects_before_writes(factory):
    wrong = import_statement(
        factory, HOME.id, GEORGE.id, elba(), provider=BankProvider.RAIFFEISEN
    )
    assert wrong.errors[0].code == "provider_mismatch"
    foreign = import_statement(
        factory, HOME.id, ELBA.id, elba().replace(b"EUR", b"USD")
    )
    assert foreign.errors[0].code == "unsupported_currency"
    assert_counts(factory, 0, 0)


def test_coverage_constraints_apply_to_direct_inserts(factory):
    with pytest.raises(IntegrityError), factory.begin() as session:
        session.execute(
            BatchRow.__table__.insert(),
            {
                "id": uuid4(),
                "account_id": GEORGE.id,
                "bank_provider": "george",
                "imported_at": "2026-09-01T00:00:00+00:00",
                "file_sha256": "a" * 64,
                "coverage_start": SECOND,
                "coverage_end": FIRST,
            },
        )


@pytest.mark.parametrize(
    ("prior", "requested", "warn"),
    [
        (None, None, False),
        (COVERAGE, None, False),
        (COVERAGE, CompleteCoverage(FIRST, SECOND), False),
        (COVERAGE, CompleteCoverage(FIRST, FIRST), True),
        (None, COVERAGE, True),
    ],
)
def test_exact_repeat_reports_unapplied_coverage_without_changing_history(
    factory, prior, requested, warn
):
    raw = elba()
    first = import_statement(factory, HOME.id, ELBA.id, raw, coverage=prior)
    with factory.begin() as session:
        original = repo.get_batch(session, HOME.id, first.batch_id)
    repeated = import_statement(factory, HOME.id, ELBA.id, raw, coverage=requested)
    assert repeated.outcome == "already_imported"
    assert repeated.batch_id == first.batch_id
    assert repeated.total_count == repeated.duplicate_count == 1
    assert repeated.imported_count == 0
    expected = ["ownership_unverified", "duplicate_file"]
    if warn:
        expected.append("coverage_not_updated")
    assert [issue.code for issue in repeated.warnings] == expected
    with factory.begin() as session:
        assert repo.get_batch(session, HOME.id, first.batch_id) == original
    assert_counts(factory, 1, 1)


def test_changed_george_routing_blocks_the_entire_snapshot(factory):
    original = george(george_row("", partner_account="123456"))
    changed = george(
        george_row("", partner_account="654321"), george_row(day="02.09.2026")
    )
    assert (
        import_statement(
            factory, HOME.id, GEORGE.id, original, coverage=COVERAGE
        ).imported_count
        == 1
    )
    result = import_statement(factory, HOME.id, GEORGE.id, changed, coverage=COVERAGE)
    assert result.outcome == "review_required"
    assert result.warnings[-1].code == "conflicting_snapshot"
    assert result.missing_count == 1
    assert result.duplicate_count == result.imported_count == 0
    assert_counts(factory, 1, 1)


@pytest.mark.parametrize("account", [GEORGE, ELBA])
def test_upgrade_from_0002_preserves_rows_and_matches_only_with_sufficient_facts(
    factory, config, account
):
    raw = george(george_row()) if account == GEORGE else elba()
    first = import_statement(factory, HOME.id, account.id, raw, coverage=COVERAGE)
    with factory.begin() as session:
        [original] = repo.list_transactions(session, HOME.id)
    # Recreate the previous branch schema on this disposable database.
    command.downgrade(config, "0002")
    command.upgrade(config, "head")
    with factory.begin() as session:
        assert repo.get_transaction(session, HOME.id, original.id) == replace(
            original, source_metadata_hash=None
        )
    repeat = import_statement(factory, HOME.id, account.id, raw)
    assert repeat.outcome == "already_imported"
    assert repeat.batch_id == first.batch_id
    encoding = "utf-16-le" if account == GEORGE else "utf-8"
    reformatted = raw.removesuffix("\r\n".encode(encoding))
    overlap = import_statement(
        factory, HOME.id, account.id, reformatted, coverage=COVERAGE
    )
    assert overlap.imported_count == 0
    if account == GEORGE:
        assert overlap.outcome == "review_required"
        assert overlap.ambiguous_count == 1 and overlap.duplicate_count == 0
        assert_counts(factory, 1, 1)
    else:
        assert overlap.outcome == "imported" and overlap.duplicate_count == 1
        assert_counts(factory, 2, 1)
