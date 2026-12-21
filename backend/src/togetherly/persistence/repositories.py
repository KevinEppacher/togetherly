"""Call inside create_session_factory(engine).begin(). Writes execute immediately, never commit."""

from collections.abc import Iterator, Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from togetherly.models import (
    BankAccount,
    Category,
    Household,
    HouseholdMember,
    ImportBatch,
    Transaction,
    User,
    utc_now,
)

from . import mappers
from .models import (
    AccountRow,
    BatchRow,
    CategoryRow,
    HouseholdRow,
    MemberRow,
    TransactionRow,
    UserRow,
)


def create_user(session: Session, user: User) -> None:
    session.execute(insert(UserRow), [mappers.user_to_orm_values(user)])


def get_user(session: Session, user_id: UUID) -> User | None:
    row = session.get(UserRow, user_id)
    return mappers.user_from_row(row) if row else None


def create_household(session: Session, household: Household) -> None:
    session.execute(insert(HouseholdRow), [mappers.household_to_orm_values(household)])


def get_household(session: Session, household_id: UUID) -> Household | None:
    row = session.get(HouseholdRow, household_id)
    return mappers.household_from_row(row) if row else None


def add_member(session: Session, member: HouseholdMember) -> None:
    session.execute(insert(MemberRow), [mappers.member_to_orm_values(member)])


def list_members(session: Session, household_id: UUID) -> list[HouseholdMember]:
    rows = session.scalars(
        select(MemberRow)
        .where(MemberRow.household_id == household_id)
        .order_by(MemberRow.id)
    )
    return [mappers.member_from_row(row) for row in rows]


def remove_member(session: Session, household_id: UUID, user_id: UUID) -> None:
    session.execute(
        delete(MemberRow).where(
            MemberRow.household_id == household_id, MemberRow.user_id == user_id
        )
    )


def create_account(session: Session, account: BankAccount) -> None:
    session.execute(insert(AccountRow), [mappers.account_to_orm_values(account)])


def get_account(
    session: Session, household_id: UUID, account_id: UUID
) -> BankAccount | None:
    row = session.scalar(
        select(AccountRow).where(
            AccountRow.household_id == household_id, AccountRow.id == account_id
        )
    )
    return mappers.account_from_row(row) if row else None


def archive_account(session: Session, household_id: UUID, account_id: UUID) -> None:
    session.execute(
        update(AccountRow)
        .where(AccountRow.household_id == household_id, AccountRow.id == account_id)
        .values(is_active=False, updated_at=utc_now().isoformat())
    )


def create_category(session: Session, category: Category) -> None:
    session.execute(insert(CategoryRow), [mappers.category_to_orm_values(category)])


def get_category(
    session: Session, household_id: UUID, category_id: UUID
) -> Category | None:
    row = session.scalar(
        select(CategoryRow).where(
            CategoryRow.household_id == household_id, CategoryRow.id == category_id
        )
    )
    return mappers.category_from_row(row) if row else None


def archive_category(session: Session, household_id: UUID, category_id: UUID) -> None:
    session.execute(
        update(CategoryRow)
        .where(CategoryRow.household_id == household_id, CategoryRow.id == category_id)
        .values(is_active=False, updated_at=utc_now().isoformat())
    )


def register_batch(session: Session, batch: ImportBatch) -> None:
    session.execute(insert(BatchRow), [mappers.batch_to_orm_values(batch)])


def get_batch(
    session: Session, household_id: UUID, batch_id: UUID
) -> ImportBatch | None:
    row = session.scalar(
        select(BatchRow)
        .join(AccountRow)
        .where(AccountRow.household_id == household_id, BatchRow.id == batch_id)
    )
    return mappers.batch_from_row(row) if row else None


def add_transactions(
    session: Session, household_id: UUID, transactions: Sequence[Transaction]
) -> None:
    if transactions:
        session.execute(
            insert(TransactionRow),
            [
                mappers.transaction_to_orm_values(transaction, household_id)
                for transaction in transactions
            ],
        )


def get_transaction(
    session: Session, household_id: UUID, transaction_id: UUID
) -> Transaction | None:
    row = session.scalar(
        select(TransactionRow).where(
            TransactionRow.household_id == household_id,
            TransactionRow.id == transaction_id,
        )
    )
    return mappers.transaction_from_row(row) if row else None


def assign_category(
    session: Session, household_id: UUID, transaction_id: UUID, category_id: UUID | None
) -> None:
    session.execute(
        update(TransactionRow)
        .where(
            TransactionRow.household_id == household_id,
            TransactionRow.id == transaction_id,
        )
        .values(category_id=category_id)
    )


def list_transactions(
    session: Session,
    household_id: UUID,
    *,
    account_id: UUID | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Transaction]:
    """Inclusive booking dates in ascending order, breaking ties by UUID."""
    query = select(TransactionRow).where(TransactionRow.household_id == household_id)
    if account_id is not None:
        query = query.where(TransactionRow.account_id == account_id)
    if start is not None:
        query = query.where(TransactionRow.booking_date >= start)
    if end is not None:
        query = query.where(TransactionRow.booking_date <= end)
    rows = session.scalars(
        query.order_by(TransactionRow.booking_date, TransactionRow.id)
    )
    return [mappers.transaction_from_row(row) for row in rows]


def reserve_import_writer(session: Session) -> None:
    """Acquire SQLite's write reservation before any reads, without changing rows."""
    session.connection().exec_driver_sql("UPDATE import_batches SET id=id WHERE 0")


def find_batch_by_digest(
    session: Session, account_id: UUID, digest: str
) -> ImportBatch | None:
    row = session.scalar(
        select(BatchRow).where(
            BatchRow.account_id == account_id, BatchRow.file_sha256 == digest
        )
    )
    return mappers.batch_from_row(row) if row else None


def prior_booking_ranges(
    session: Session, household_id: UUID, account_id: UUID, start: date, end: date
) -> Iterator[tuple[date, date]]:
    """Include observed days as well as complete periods with empty days."""
    periods = select(BatchRow.coverage_start, BatchRow.coverage_end).where(
        BatchRow.account_id == account_id,
        BatchRow.coverage_start <= end,
        BatchRow.coverage_end >= start,
    )
    days = select(TransactionRow.booking_date, TransactionRow.booking_date).where(
        TransactionRow.household_id == household_id,
        TransactionRow.account_id == account_id,
        TransactionRow.booking_date.between(start, end),
    )
    query = periods.union(days).order_by(BatchRow.coverage_start)
    yield from session.execute(query)


def import_history(
    session: Session, household_id: UUID, account_id: UUID, start: date, end: date
) -> Iterator[tuple[Transaction, bool]]:
    query = (
        select(TransactionRow, BatchRow.coverage_start, BatchRow.coverage_end)
        .join(BatchRow)
        .where(
            TransactionRow.household_id == household_id,
            TransactionRow.account_id == account_id,
            TransactionRow.booking_date.between(start, end),
        )
        .execution_options(yield_per=500)
    )
    for row, first, last in session.execute(query):
        complete = (
            first is not None and last is not None and first <= row.booking_date <= last
        )
        yield mappers.transaction_from_row(row), complete


def households(session: Session) -> list[Household]:
    return [
        mappers.household_from_row(row)
        for row in session.scalars(
            select(HouseholdRow).order_by(HouseholdRow.name, HouseholdRow.id)
        )
    ]


def residents(session: Session, household_id: UUID) -> list[User]:
    rows = session.scalars(
        select(UserRow)
        .join(MemberRow)
        .where(MemberRow.household_id == household_id)
        .order_by(UserRow.display_name, UserRow.id)
    )
    return [mappers.user_from_row(row) for row in rows]


def accounts(session: Session, household_id: UUID) -> list[BankAccount]:
    rows = session.scalars(
        select(AccountRow)
        .where(AccountRow.household_id == household_id)
        .order_by(AccountRow.display_name, AccountRow.id)
    )
    return [mappers.account_from_row(row) for row in rows]


def categories(session: Session, household_id: UUID) -> list[Category]:
    rows = session.scalars(
        select(CategoryRow)
        .where(CategoryRow.household_id == household_id)
        .order_by(CategoryRow.name)
    )
    return [mappers.category_from_row(row) for row in rows]


def has_imports(session: Session, account: BankAccount) -> bool:
    return (
        session.scalar(
            select(BatchRow.id).where(BatchRow.account_id == account.id).limit(1)
        )
        is not None
    )


def update_account(session: Session, account: BankAccount) -> None:
    session.execute(
        update(AccountRow)
        .where(
            AccountRow.household_id == account.household_id, AccountRow.id == account.id
        )
        .values(**mappers.account_to_orm_values(account))
    )
