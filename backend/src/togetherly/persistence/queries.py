from dataclasses import replace
from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from togetherly.models import BankProvider, Transaction

from . import repositories as repo
from .mappers import transaction_from_row
from .models import AccountRow, BatchRow, DecisionRow, TransactionRow

Magnitude = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,18})$")]
MAX_MAGNITUDE = 2**63


class TransactionFilters(BaseModel, extra="forbid"):
    account_id: UUID | None = None
    owner_id: UUID | None = None
    category_id: UUID | None = None
    batch_id: UUID | None = None
    provider: BankProvider | None = None
    start: date | None = None
    end: date | None = None
    direction: Literal["incoming", "outgoing"] | None = None
    min_minor: Magnitude | None = None
    max_minor: Magnitude | None = None
    q: str = Field("", max_length=256)
    sort: Literal["booking_date", "amount", "counterparty"] = "booking_date"
    order: Literal["asc", "desc"] = "desc"
    page: int = Field(1, ge=1, le=1_000_000_000)
    size: int = Field(25, ge=1, le=100)

    @model_validator(mode="after")
    def ranges(self) -> Self:
        if self.start and self.end and self.start > self.end:
            raise ValueError
        if (
            not int(self.min_minor or 0)
            <= int(self.max_minor or MAX_MAGNITUDE)
            <= MAX_MAGNITUDE
        ):
            raise ValueError
        return self


def search(
    session: Session, household_id: UUID, filters: TransactionFilters
) -> tuple[int, list[Transaction]]:
    if (
        filters.account_id
        and not repo.get_account(session, household_id, filters.account_id)
        or filters.owner_id
        and not any(
            member.user_id == filters.owner_id
            for member in repo.list_members(session, household_id)
        )
        or filters.batch_id
        and not repo.get_batch(session, household_id, filters.batch_id)
        or filters.category_id
        and not repo.get_category(session, household_id, filters.category_id)
    ):
        raise LookupError
    category = func.coalesce(DecisionRow.category_id, TransactionRow.category_id)
    query = (
        select(TransactionRow, category)
        .outerjoin(DecisionRow, DecisionRow.transaction_id == TransactionRow.id)
        .join(AccountRow, AccountRow.id == TransactionRow.account_id)
        .where(
            TransactionRow.household_id == household_id,
            AccountRow.household_id == household_id,
        )
    )
    for column, value in [
        (TransactionRow.account_id, filters.account_id),
        (AccountRow.owner_id, filters.owner_id),
        (AccountRow.bank_provider, filters.provider),
        (category, filters.category_id),
        (TransactionRow.import_batch_id, filters.batch_id),
    ]:
        if value is not None:
            query = query.where(column == value)
    if filters.start:
        query = query.where(TransactionRow.booking_date >= filters.start)
    if filters.end:
        query = query.where(TransactionRow.booking_date <= filters.end)
    amount = TransactionRow.amount_minor
    if filters.direction:
        query = query.where(
            amount > 0 if filters.direction == "incoming" else amount < 0
        )
    # SQLite cannot take abs of the minimum signed integer.
    minimum = int(filters.min_minor or 0)
    maximum = int(filters.max_minor or MAX_MAGNITUDE)
    if minimum:
        query = query.where(
            amount == -MAX_MAGNITUDE
            if minimum == MAX_MAGNITUDE
            else or_(amount <= -minimum, amount >= minimum)
        )
    if maximum < MAX_MAGNITUDE:
        query = query.where(amount.between(-maximum, maximum))
    if filters.q:
        needle = filters.q.casefold()
        query = query.where(
            or_(
                func.instr(func.casefold(TransactionRow.description), needle) > 0,
                func.instr(func.casefold(TransactionRow.counterparty_name), needle) > 0,
            )
        )
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    column = {
        "booking_date": TransactionRow.booking_date,
        "counterparty": func.casefold(TransactionRow.counterparty_name),
        "amount": amount,
    }[filters.sort]
    rows = session.execute(
        query.order_by(
            column.desc() if filters.order == "desc" else column, TransactionRow.id
        )
        .limit(filters.size)
        .offset((filters.page - 1) * filters.size)
    )
    return total or 0, [
        replace(transaction_from_row(row), category_id=cat) for row, cat in rows
    ]


def history(
    session: Session, household_id: UUID, batch_id: UUID | None = None
) -> list[dict]:
    query = (
        select(
            BatchRow.id,
            BatchRow.account_id,
            BatchRow.bank_provider,
            BatchRow.imported_at,
            BatchRow.coverage_start,
            BatchRow.coverage_end,
            func.count(TransactionRow.id).label("count"),
            func.min(TransactionRow.booking_date).label("first"),
            func.max(TransactionRow.booking_date).label("last"),
        )
        .join(AccountRow, AccountRow.id == BatchRow.account_id)
        .outerjoin(TransactionRow, TransactionRow.import_batch_id == BatchRow.id)
        .where(AccountRow.household_id == household_id)
        .group_by(BatchRow.id)
        .order_by(BatchRow.imported_at.desc(), BatchRow.id)
    )
    if batch_id:
        query = query.where(BatchRow.id == batch_id)
    return [dict(row) for row in session.execute(query).mappings()]
