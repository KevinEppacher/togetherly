from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from alembic import command
from sqlalchemy import delete, inspect, update
from sqlalchemy.exc import IntegrityError

from togetherly.models import (
    BankAccount,
    BankProvider,
    Category,
    Household,
    HouseholdMember,
    ImportBatch,
    Transaction,
    User,
)
from togetherly.persistence import mappers
from togetherly.persistence import repositories as repo
from togetherly.persistence.database import create_session_factory
from togetherly.persistence.models import (
    AccountRow,
    CategoryRow,
    TransactionRow,
    UserRow,
)


def test_migration_lifecycle(engine, config):
    schema = inspect(engine)
    assert set(schema.get_table_names()) == {
        "users",
        "households",
        "household_members",
        "categories",
        "bank_accounts",
        "import_batches",
        "transactions",
        "alembic_version",
        "expense_settings",
        "expense_rules",
        "expense_decisions",
        "settlements",
        "settlement_completions",
    }
    assert len(schema.get_foreign_keys("transactions")) == 3
    assert len(schema.get_indexes("transactions")) == 2
    assert len(schema.get_unique_constraints("household_members")) == 1
    with engine.connect() as first, engine.connect() as second:
        for connection in (first, second):
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
            assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000
    command.check(config)
    command.downgrade(config, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    command.upgrade(config, "head")
    command.check(config)


user = User(display_name="Synthetic")
home = Household(name="Example")
other_household = Household(name="Other")
member = HouseholdMember(household_id=home.id, user_id=user.id)
account = BankAccount(
    household_id=home.id,
    owner_id=user.id,
    display_name="Example",
    bank_provider=BankProvider.GEORGE,
    iban="AT00 0000 0000 0000 0000",
)
second_account = replace(account, id=uuid4(), iban=None)
category = Category(household_id=home.id, name=" Straße ", system_key="test_key")
other_category = replace(category, id=uuid4(), household_id=other_household.id)
batch = ImportBatch(
    account_id=account.id, bank_provider=account.bank_provider, file_sha256="ab" * 32
)
second_batch = replace(batch, id=uuid4(), account_id=second_account.id)
day = date(2025, 1, 1)
transaction = Transaction(
    account_id=account.id,
    import_batch_id=batch.id,
    booking_date=day,
    amount_minor=-125050,
    currency="EUR",
    description="  Synthetic\nText  ",
    source_timestamp=datetime(2025, 1, 1, 11, 45),
    value_date=day,
    counterparty_name=" Example ",
    counterparty_iban="at00 0000",
    source_reference="synthetic",
    category_id=category.id,
    created_at=datetime(2025, 1, 1, 12, tzinfo=timezone(timedelta(hours=2))),
)


@pytest.fixture
def begin(engine):
    factory = create_session_factory(engine)
    with factory.begin() as session:
        repo.create_user(session, user)
        repo.create_household(session, home)
        repo.create_household(session, other_household)
        repo.add_member(session, member)
        repo.create_account(session, account)
        repo.create_account(session, second_account)
        repo.create_category(session, category)
        repo.create_category(session, other_category)
        repo.register_batch(session, batch)
        repo.register_batch(session, second_batch)
    return factory.begin


def test_round_trips_and_repeated_upgrade(begin, config):
    with begin() as session:
        repo.add_transactions(session, home.id, [transaction])
    command.upgrade(config, "head")
    with begin() as session:
        assert repo.get_user(session, user.id) == user
        assert repo.get_household(session, home.id) == home
        assert repo.list_members(session, home.id) == [member]
        assert repo.get_account(session, home.id, account.id) == account
        assert repo.get_account(session, home.id, second_account.id) == second_account
        assert repo.get_category(session, home.id, category.id) == category
        assert repo.get_batch(session, home.id, batch.id) == batch
        stored = repo.get_transaction(session, home.id, transaction.id)
        assert stored == transaction
        assert stored.created_at.tzinfo is UTC and stored.created_at.hour == 10
        assert stored.source_timestamp.tzinfo is None
        assert repo.get_transaction(session, other_household.id, transaction.id) is None
        assert repo.get_batch(session, other_household.id, batch.id) is None
        assert repo.get_category(session, other_household.id, category.id) is None
        assert repo.get_account(session, other_household.id, account.id) is None
        assert repo.list_transactions(session, other_household.id) == []


@pytest.mark.parametrize(
    "write",
    [
        lambda session: repo.create_user(session, user),
        lambda session: repo.add_member(session, replace(member, id=uuid4())),
        lambda session: repo.add_member(
            session, replace(member, id=uuid4(), user_id=uuid4())
        ),
        lambda session: repo.remove_member(session, home.id, user.id),
        lambda session: repo.create_account(
            session,
            replace(second_account, id=uuid4(), household_id=other_household.id),
        ),
        lambda session: repo.create_account(
            session, replace(second_account, id=uuid4(), iban="at00 0000000000000000")
        ),
        lambda session: repo.create_category(
            session, replace(category, id=uuid4(), name="STRASSE", system_key=None)
        ),
        lambda session: repo.create_category(
            session, replace(category, id=uuid4(), name="Other")
        ),
        lambda session: repo.register_batch(
            session, replace(batch, id=uuid4(), file_sha256=batch.file_sha256.upper())
        ),
        lambda session: repo.register_batch(
            session,
            replace(
                batch,
                id=uuid4(),
                file_sha256="a" * 64,
                bank_provider=BankProvider.RAIFFEISEN,
            ),
        ),
        lambda session: repo.add_transactions(
            session, home.id, [replace(transaction, import_batch_id=second_batch.id)]
        ),
        lambda session: repo.add_transactions(
            session, home.id, [replace(transaction, category_id=other_category.id)]
        ),
        lambda session: repo.add_transactions(
            session, other_household.id, [replace(transaction, category_id=None)]
        ),
    ],
    ids=[
        "duplicate-user",
        "duplicate-membership",
        "unknown-member",
        "remove-account-owner",
        "non-member-owner",
        "normalized-iban",
        "casefolded-name",
        "system-key",
        "duplicate-file",
        "provider-mismatch",
        "unrelated-batch",
        "foreign-category",
        "foreign-account",
    ],
)
def test_constraint_violations(begin, write):
    with pytest.raises(IntegrityError) as error, begin() as session:
        write(session)
    assert account.iban not in str(error.value)
    assert transaction.description not in str(error.value)


def test_bulk_order_and_range(begin):
    first = replace(transaction, id=UUID(int=1))
    identical = replace(first, id=UUID(int=2))
    later = replace(
        transaction,
        id=UUID(int=3),
        booking_date=day + timedelta(days=1),
        account_id=second_account.id,
        import_batch_id=second_batch.id,
        amount_minor=2**63 - 1,
        source_timestamp=None,
        category_id=None,
    )
    with begin() as session:
        repo.add_transactions(session, home.id, [later, identical, first])
    with begin() as session:
        assert repo.list_transactions(session, home.id) == [first, identical, later]
        assert repo.list_transactions(session, home.id, account_id=account.id) == [
            first,
            identical,
        ]
        assert repo.list_transactions(session, home.id, start=day, end=day) == [
            first,
            identical,
        ]
        assert repo.list_transactions(session, home.id, start=later.booking_date) == [
            later
        ]


def test_atomic_rollback(begin):
    new = replace(batch, id=uuid4(), file_sha256="f" * 64)
    valid = replace(transaction, import_batch_id=new.id)
    with pytest.raises(IntegrityError), begin() as session:
        repo.register_batch(session, new)
        repo.add_transactions(
            session,
            home.id,
            [valid, replace(valid, id=uuid4(), category_id=other_category.id)],
        )
    with begin() as session:
        assert repo.list_transactions(session, home.id) == []
        assert repo.get_batch(session, home.id, new.id) is None


def test_history_and_classification(begin):
    with begin() as session:
        repo.add_transactions(session, home.id, [transaction])
    for statement in (
        delete(AccountRow),
        delete(CategoryRow),
        delete(UserRow),
        update(TransactionRow).values(amount_minor=0),
        update(TransactionRow).values(description=""),
    ):
        with pytest.raises(IntegrityError), begin() as session:
            session.execute(statement)
    with pytest.raises(IntegrityError), begin() as session:
        repo.assign_category(session, home.id, transaction.id, other_category.id)
    with begin() as session:
        repo.assign_category(session, home.id, transaction.id, None)
        assert repo.get_transaction(session, home.id, transaction.id) == replace(
            transaction, category_id=None
        )
        repo.assign_category(session, home.id, transaction.id, category.id)
        repo.archive_category(session, home.id, category.id)
        repo.archive_account(session, home.id, account.id)
    with begin() as session:
        assert not repo.get_category(session, home.id, category.id).is_active
        assert not repo.get_account(session, home.id, account.id).is_active
        assert repo.get_transaction(session, home.id, transaction.id) == transaction


@pytest.mark.parametrize("description", ["", "    ", "\t\n", "  Original\r\nText  "])
def test_transaction_description_survives_commit(begin, description):
    original = replace(transaction, description=description)
    with begin() as session:
        repo.add_transactions(session, home.id, [original])
    with begin() as session:
        assert repo.get_transaction(session, home.id, original.id) == original


def test_storage_requires_description_and_integer_minor_units(begin):
    for changes in ({"description": None}, {"amount_minor": "invalid"}):
        values = mappers.transaction_to_orm_values(transaction, home.id)
        with pytest.raises(IntegrityError), begin() as session:
            session.execute(TransactionRow.__table__.insert(), values | changes)


@pytest.mark.parametrize(
    "timestamp",
    [
        None,
        datetime(2025, 1, 1, 12),
        datetime(2025, 1, 1, 12, tzinfo=timezone(timedelta(hours=1))),
    ],
)
def test_transaction_mapper_preserves_source_time_and_empty_text(timestamp):
    original = replace(
        transaction, source_timestamp=timestamp, description="", category_id=None
    )
    row = TransactionRow(**mappers.transaction_to_orm_values(original, home.id))
    assert row.household_id == home.id
    assert row.source_timestamp == (timestamp.isoformat() if timestamp else None)
    assert row.created_at == original.created_at.isoformat()
    assert mappers.transaction_from_row(row) == original


def test_category_mapper_keeps_display_name_separate_from_comparison_key():
    row = CategoryRow(**mappers.category_to_orm_values(category))
    assert row.normalized_name == "strasse"
    assert mappers.category_from_row(row) == category


@pytest.mark.parametrize(
    "invalid",
    ["", "a" * 63, "a" * 65, "z" * 64, "F" * 64, "a" * 64 + "\x00", b"a" * 64],
)
def test_invalid_source_metadata_hash_is_rejected_by_domain_and_sqlite(begin, invalid):
    with pytest.raises(ValueError, match="metadata hash"):
        replace(transaction, source_metadata_hash=invalid)
    values = mappers.transaction_to_orm_values(transaction, home.id)
    values["source_metadata_hash"] = invalid
    with pytest.raises(IntegrityError), begin() as session:
        session.execute(TransactionRow.__table__.insert(), values)


@pytest.mark.parametrize("digest", [None, "ab" * 32])
def test_source_metadata_round_trip_and_immutability(begin, digest):
    original = replace(transaction, source_metadata_hash=digest)
    with begin() as session:
        repo.add_transactions(session, home.id, [original])
    with pytest.raises(IntegrityError), begin() as session:
        session.execute(update(TransactionRow).values(source_metadata_hash="cd" * 32))
    with begin() as session:
        repo.assign_category(session, home.id, original.id, None)
        assert repo.get_transaction(session, home.id, original.id) == replace(
            original, category_id=None
        )
