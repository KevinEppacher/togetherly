from dataclasses import replace
from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, field_validator

from togetherly.importers import DEFAULT_LIMITS, CompleteCoverage
from togetherly.models import BankProvider, Transaction
from togetherly.persistence import queries, repositories
from togetherly.persistence.models import DecisionRow
from togetherly.services.bank_import import (
    ImportOutcome,
    ImportResult,
    import_statement,
)

from .management import Database, Selected

router = APIRouter(prefix="/households/{household_id}")


class TransactionView(BaseModel, from_attributes=True):
    id: UUID
    account_id: UUID
    booking_date: date
    description: str
    counterparty_name: str | None
    category_id: UUID | None
    amount_minor: str
    currency: str

    @field_validator("amount_minor", mode="before")
    @classmethod
    def decimal_string(cls, value: int) -> str:
        return str(value)


class Detail(TransactionView):
    import_batch_id: UUID
    secondary_date: date | None
    source_timestamp: datetime | None
    counterparty_iban: str | None


class Page(BaseModel):
    total: int
    items: list[TransactionView]


class BatchView(BaseModel):
    id: UUID
    account_id: UUID
    imported_at: datetime
    bank_provider: BankProvider
    coverage_start: date | None
    coverage_end: date | None
    first: date | None
    last: date | None
    count: int


@router.get("/transactions")
def search(
    selected: Selected,
    session: Database,
    filters: Annotated[queries.TransactionFilters, Query()],
) -> Page:
    total, items = queries.search(session, selected, filters)
    return Page(
        total=total, items=[TransactionView.model_validate(item) for item in items]
    )


@router.get("/transactions/{transaction_id}", response_model=Detail)
def transaction(
    selected: Selected, transaction_id: UUID, session: Database
) -> Transaction:
    result = repositories.get_transaction(session, selected, transaction_id)
    if result is None:
        raise LookupError
    decision = session.get(DecisionRow, transaction_id)
    return replace(result, category_id=decision.category_id) if decision else result


@router.get("/imports", response_model=list[BatchView])
def history(selected: Selected, session: Database) -> list[dict]:
    return queries.history(session, selected)


@router.get("/imports/{batch_id}", response_model=BatchView)
def batch(selected: Selected, batch_id: UUID, session: Database) -> dict:
    rows = queries.history(session, selected, batch_id)
    if not rows:
        raise LookupError
    return rows[0]


async def statement_bytes(request: Request) -> bytes:
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > DEFAULT_LIMITS.max_bytes:
            raise HTTPException(413, "file_too_large")
        content.extend(chunk)
    return bytes(content)


@router.post("/accounts/{account_id}/imports")
async def upload(
    household_id: UUID,
    account_id: UUID,
    request: Request,
    response: Response,
    provider: BankProvider | None = None,
    coverage_start: date | None = None,
    coverage_end: date | None = None,
) -> ImportResult:
    coverage = None
    if coverage_start or coverage_end:
        if not coverage_start or not coverage_end or coverage_start > coverage_end:
            raise HTTPException(422, "invalid_coverage")
        coverage = CompleteCoverage(coverage_start, coverage_end)
    result = await run_in_threadpool(
        import_statement,
        request.app.state.sessions,
        household_id,
        account_id,
        await statement_bytes(request),
        provider=provider,
        coverage=coverage,
    )
    if result.outcome == ImportOutcome.REJECTED:
        response.status_code = (
            500 if result.errors[0].code == "persistence_failure" else 422
        )
    return result
