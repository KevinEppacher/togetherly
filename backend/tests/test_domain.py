from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from togetherly.models import (
    BankAccount,
    BankProvider,
    Category,
    Household,
    HouseholdMember,
    ImportBatch,
    Transaction,
    User,
    to_minor_units,
)


@pytest.mark.parametrize(
    ("amount", "minor"),
    [
        ("0.01", 1),
        ("-0.01", -1),
        ("-1250.50", -125050),
        ("1250.50", 125050),
        ("92233720368547758.07", 2**63 - 1),
        ("-92233720368547758.08", -(2**63)),
    ],
)
def test_exact_eur(amount, minor):
    assert to_minor_units(Decimal(amount)) == minor


@pytest.mark.parametrize(
    "value",
    [
        Decimal("1.001"),
        Decimal("Infinity"),
        Decimal("NaN"),
        Decimal("92233720368547758.08"),
        1.25,
    ],
)
def test_invalid_money(value):
    with pytest.raises(ValueError):
        to_minor_units(value)


def test_profile_and_household():
    assert User(display_name="Test").preferred_locale == "en"
    assert (
        User(display_name="Test", preferred_locale="de-AT").preferred_locale == "de-AT"
    )
    home = Household(name="Test")
    assert (home.default_currency, home.timezone) == ("EUR", "Europe/Vienna")
    account = BankAccount(
        household_id=home.id,
        owner_id=uuid4(),
        display_name="Test",
        bank_provider=BankProvider.RAIFFEISEN,
        iban=" at00 0000 0000 0000 0000 ",
    )
    assert account.iban == "AT" + "0" * 18
    assert replace(account, iban=None).iban is None
    assert Category(household_id=home.id, name=" Custom ").name == " Custom "


@pytest.mark.parametrize(
    "factory",
    [
        lambda: User(display_name=" "),
        lambda: User(display_name="Test", preferred_locale="de"),
        lambda: User(display_name="Test", created_at=datetime(2024, 1, 1)),
        lambda: Household(name=""),
        lambda: Household(name="Test", timezone="Invalid/Test"),
        lambda: Household(name="Test", default_currency="USD"),
        lambda: Category(household_id=uuid4(), name=" "),
        lambda: Category(household_id=uuid4(), name="Test", system_key="Bad key"),
        lambda: ImportBatch(
            account_id=uuid4(), bank_provider="unknown", file_sha256="a" * 64
        ),
        lambda: ImportBatch(
            account_id=uuid4(), bank_provider=BankProvider.GEORGE, file_sha256="x" * 64
        ),
        lambda: BankAccount(
            household_id=uuid4(),
            owner_id=uuid4(),
            display_name="Test",
            bank_provider=BankProvider.GEORGE,
            currency="USD",
        ),
    ],
)
def test_invalid_entities(factory):
    with pytest.raises(ValueError):
        factory()


@pytest.fixture
def transaction():
    return Transaction(
        account_id=uuid4(),
        import_batch_id=uuid4(),
        booking_date=date(2025, 1, 1),
        amount_minor=-1,
        currency="EUR",
        description="  Original\nText  ",
    )


def test_immutable_transaction(transaction):
    assert transaction.description == "  Original\nText  "
    assert (
        transaction.source_timestamp
        is transaction.counterparty_name
        is transaction.category_id
        is None
    )
    assert replace(transaction, amount_minor=1).amount_minor == 1
    with pytest.raises(FrozenInstanceError):
        transaction.amount_minor = 0
    for changes in (
        {"currency": "USD"},
        {"amount_minor": True},
        {"amount_minor": 1.2},
        {"amount_minor": 2**63},
        {"booking_date": datetime(2025, 1, 1)},
        {"description": None},
        {"account_id": None},
    ):
        with pytest.raises(ValueError):
            replace(transaction, **changes)


@pytest.mark.parametrize("description", ["", "   ", "\t\r\n", "  Überweisung\n  "])
def test_description_preserves_every_character(transaction, description):
    assert replace(transaction, description=description).description == description


@pytest.mark.parametrize("description", [None, 0, False, b"", []])
def test_description_requires_text(transaction, description):
    with pytest.raises(ValueError, match="description"):
        replace(transaction, description=description)


def test_entity_defaults_and_replacement(transaction):
    user = User(display_name="Example")
    household = Household(name="Example")
    member = HouseholdMember(household_id=household.id, user_id=user.id)
    account = BankAccount(
        household_id=household.id,
        owner_id=user.id,
        display_name="Test",
        bank_provider=BankProvider.GEORGE,
    )
    category = Category(household_id=household.id, name="Test")
    batch = ImportBatch(
        account_id=account.id, bank_provider=account.bank_provider, file_sha256="a" * 64
    )
    entities = (user, household, member, account, category, batch, transaction)
    assert len({entity.id for entity in entities}) == len(entities)
    for entity in entities:
        assert entity.id.version == 4
        assert replace(entity) == entity
    for entity in (user, household, member, account, category, transaction):
        assert entity.created_at.tzinfo is UTC
    for entity in (user, household, account, category):
        assert entity.updated_at.tzinfo is UTC
    assert batch.imported_at.tzinfo is UTC
    local = datetime(2025, 1, 1, 10, tzinfo=timezone(timedelta(hours=2)))
    updated = replace(user, updated_at=local)
    assert updated.updated_at.tzinfo is UTC and updated.updated_at.hour == 8
    imported = replace(batch, imported_at=local)
    assert imported.imported_at.tzinfo is UTC and imported.imported_at.hour == 8
