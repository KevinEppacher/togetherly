"""Explicit conversions between domain records and SQLite storage values."""

from datetime import date, datetime
from uuid import UUID

from togetherly.models import (
    BankAccount,
    BankProvider,
    Category,
    Household,
    HouseholdMember,
    ImportBatch,
    Transaction,
    User,
    category_key,
)

from .models import (
    AccountRow,
    BatchRow,
    CategoryRow,
    HouseholdRow,
    MemberRow,
    TransactionRow,
    UserRow,
)

type OrmValues = dict[str, UUID | str | int | bool | date | None]


def user_to_orm_values(user: User) -> OrmValues:
    return {
        "display_name": user.display_name,
        "preferred_locale": user.preferred_locale,
        "id": user.id,
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
    }


def user_from_row(row: UserRow) -> User:
    return User(
        display_name=row.display_name,
        preferred_locale=row.preferred_locale,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
        updated_at=datetime.fromisoformat(row.updated_at),
    )


def household_to_orm_values(household: Household) -> OrmValues:
    return {
        "name": household.name,
        "default_currency": household.default_currency,
        "timezone": household.timezone,
        "id": household.id,
        "created_at": household.created_at.isoformat(),
        "updated_at": household.updated_at.isoformat(),
    }


def household_from_row(row: HouseholdRow) -> Household:
    return Household(
        name=row.name,
        default_currency=row.default_currency,
        timezone=row.timezone,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
        updated_at=datetime.fromisoformat(row.updated_at),
    )


def member_to_orm_values(member: HouseholdMember) -> OrmValues:
    return {
        "household_id": member.household_id,
        "user_id": member.user_id,
        "id": member.id,
        "created_at": member.created_at.isoformat(),
    }


def member_from_row(row: MemberRow) -> HouseholdMember:
    return HouseholdMember(
        household_id=row.household_id,
        user_id=row.user_id,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
    )


def account_to_orm_values(account: BankAccount) -> OrmValues:
    return {
        "household_id": account.household_id,
        "owner_id": account.owner_id,
        "display_name": account.display_name,
        "bank_provider": account.bank_provider.value,
        "iban": account.iban,
        "currency": account.currency,
        "is_active": account.is_active,
        "id": account.id,
        "created_at": account.created_at.isoformat(),
        "updated_at": account.updated_at.isoformat(),
    }


def account_from_row(row: AccountRow) -> BankAccount:
    return BankAccount(
        household_id=row.household_id,
        owner_id=row.owner_id,
        display_name=row.display_name,
        bank_provider=BankProvider(row.bank_provider),
        iban=row.iban,
        currency=row.currency,
        is_active=row.is_active,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
        updated_at=datetime.fromisoformat(row.updated_at),
    )


def category_to_orm_values(category: Category) -> OrmValues:
    return {
        "normalized_name": category_key(category.name),
        "household_id": category.household_id,
        "name": category.name,
        "system_key": category.system_key,
        "is_active": category.is_active,
        "id": category.id,
        "created_at": category.created_at.isoformat(),
        "updated_at": category.updated_at.isoformat(),
    }


def category_from_row(row: CategoryRow) -> Category:
    return Category(
        household_id=row.household_id,
        name=row.name,
        system_key=row.system_key,
        is_active=row.is_active,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
        updated_at=datetime.fromisoformat(row.updated_at),
    )


def batch_to_orm_values(batch: ImportBatch) -> OrmValues:
    return {
        "account_id": batch.account_id,
        "bank_provider": batch.bank_provider.value,
        "coverage_start": batch.coverage_start,
        "coverage_end": batch.coverage_end,
        "file_sha256": batch.file_sha256,
        "imported_at": batch.imported_at.isoformat(),
        "id": batch.id,
    }


def batch_from_row(row: BatchRow) -> ImportBatch:
    return ImportBatch(
        account_id=row.account_id,
        bank_provider=BankProvider(row.bank_provider),
        coverage_start=row.coverage_start,
        coverage_end=row.coverage_end,
        file_sha256=row.file_sha256,
        imported_at=datetime.fromisoformat(row.imported_at),
        id=row.id,
    )


def transaction_to_orm_values(
    transaction: Transaction, household_id: UUID
) -> OrmValues:
    return {
        "household_id": household_id,
        "account_id": transaction.account_id,
        "import_batch_id": transaction.import_batch_id,
        "booking_date": transaction.booking_date,
        "amount_minor": transaction.amount_minor,
        "currency": transaction.currency,
        "description": transaction.description,
        "secondary_date": transaction.secondary_date,
        "value_date": transaction.value_date,
        "source_timestamp": transaction.source_timestamp.isoformat()
        if transaction.source_timestamp is not None
        else None,
        "counterparty_name": transaction.counterparty_name,
        "counterparty_iban": transaction.counterparty_iban,
        "source_reference": transaction.source_reference,
        "source_metadata_hash": transaction.source_metadata_hash,
        "category_id": transaction.category_id,
        "id": transaction.id,
        "created_at": transaction.created_at.isoformat(),
    }


def transaction_from_row(row: TransactionRow) -> Transaction:
    return Transaction(
        account_id=row.account_id,
        import_batch_id=row.import_batch_id,
        booking_date=row.booking_date,
        amount_minor=row.amount_minor,
        currency=row.currency,
        description=row.description,
        secondary_date=row.secondary_date,
        value_date=row.value_date,
        source_timestamp=datetime.fromisoformat(row.source_timestamp)
        if row.source_timestamp is not None
        else None,
        counterparty_name=row.counterparty_name,
        counterparty_iban=row.counterparty_iban,
        source_reference=row.source_reference,
        source_metadata_hash=row.source_metadata_hash,
        category_id=row.category_id,
        id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
    )
