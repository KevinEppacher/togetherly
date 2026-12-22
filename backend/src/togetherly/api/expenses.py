from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from togetherly.models import Category, category_key, utc_now
from togetherly.persistence import repositories as repo
from togetherly.persistence.models import (
    CategoryRow,
    CompletionRow,
    ExpenseSettingsRow,
)
from togetherly.services import decisions, expense_rules, previews, reports
from togetherly.services.classification import Rule
from togetherly.services.refunds import RefundIssue
from togetherly.services.settlement import Group, Line, Ranking, Report, rank

from .management import Database, Selected

router = APIRouter(prefix="/households/{household_id}")


class Changed(BaseModel):
    id: UUID


class Minimum(BaseModel):
    minimum: str = Field(pattern=r"^(0|[1-9][0-9]{0,18})$")


@router.get("/minimum")
def get_minimum(selected: Selected, session: Database) -> Minimum:
    return Minimum(minimum=str(reports.minimum(session, selected)))


@router.post("/minimum")
def set_minimum(selected: Selected, session: Database, data: Minimum) -> Changed:
    if int(data.minimum) > 2**63:
        raise ValueError
    session.merge(ExpenseSettingsRow(household_id=selected, minimum=data.minimum))
    return Changed(id=selected)


class CategoryEdit(BaseModel):
    id: UUID | None = None
    name: str = Field(min_length=1, max_length=150)
    active: bool = True


@router.post("/categories")
def edit_category(selected: Selected, session: Database, data: CategoryEdit) -> Changed:
    key = category_key(data.name)
    if not key or any(
        c.id != data.id and category_key(c.name) == key
        for c in repo.categories(session, selected)
    ):
        raise ValueError
    if data.id:
        row = session.get(CategoryRow, data.id)
        if not row or row.household_id != selected:
            raise LookupError
        if not data.active and (
            row.system_key == "unknown"
            or any(
                r.active and r.category_id == data.id
                for r in decisions.rules(session, selected).values()
            )
        ):
            raise ValueError
        row.name, row.normalized_name, row.is_active = data.name, key, data.active
        row.updated_at = utc_now().isoformat()
        return Changed(id=row.id)
    item = Category(household_id=selected, name=data.name)
    repo.create_category(session, item)
    return Changed(id=item.id)


@router.get("/rules")
def list_rules(
    selected: Selected, session: Database, source: UUID | None = None
) -> list[expense_rules.SavedRule]:
    return expense_rules.overview(session, selected, source)


class RuleEdit(BaseModel):
    source: UUID | None = None
    id: UUID | None = None
    rule: Rule


@router.post("/rules", response_model=Changed)
def save_rule(
    selected: Selected, session: Database, data: RuleEdit
) -> Changed | JSONResponse:
    try:
        return Changed(
            id=expense_rules.save(session, selected, data.rule, data.id, data.source)
        )
    except expense_rules.DuplicateRule as exc:
        return JSONResponse(
            status_code=409, content={"detail": "duplicateRule", "id": str(exc.key)}
        )


@router.post("/rules/{key}/remove")
def remove_rule(selected: Selected, session: Database, key: UUID) -> Changed:
    expense_rules.remove(session, selected, key)
    return Changed(id=key)


@router.post("/rules/preview")
def preview(
    selected: Selected, session: Database, rule: Rule, key: UUID | None = None
) -> list[previews.Match]:
    decisions.validate(session, selected, rule.category_id, rule.allocation, rule)
    return previews.preview(session, selected, rule, key)


@router.post("/rules/apply")
def apply_rules(
    selected: Selected, session: Database, unresolved: bool = True
) -> Changed:
    decisions.classify(session, selected, reapply=True, unresolved=unresolved)
    return Changed(id=selected)


class Decision(BaseModel):
    ids: set[UUID]
    category_id: UUID | None = None
    allocation: str | None = None
    refund_of: UUID | None = None


@router.post("/decisions")
def assign(selected: Selected, session: Database, data: Decision) -> Changed:
    try:
        decisions.decide(
            session,
            selected,
            data.ids,
            data.category_id,
            data.allocation,
            data.refund_of,
        )
    except RefundIssue as error:
        raise HTTPException(422, str(error)) from None
    return Changed(id=selected)


class Reset(BaseModel):
    ids: set[UUID]
    field: Literal["category", "allocation", "both"]


@router.post("/decisions/reset")
def reset(selected: Selected, session: Database, data: Reset) -> Changed:
    decisions.reset(session, selected, data.ids, data.field)
    return Changed(id=selected)


@router.get("/review")
def review(selected: Selected, session: Database) -> list[reports.ReviewLine]:
    return reports.review(session, selected)


@router.get("/report")
def report(selected: Selected, session: Database, start: date, end: date) -> Report:
    return reports.live(session, selected, start, end)


@router.get("/ranking")
def ranking(
    selected: Selected,
    session: Database,
    start: date,
    end: date,
    owner: str = "",
    account: str = "",
    group: Group = "all",
) -> list[Ranking]:
    if start > end:
        raise ValueError
    return rank(
        [x for x in reports.ledger(session, selected) if start <= x.day <= end],
        owner,
        account,
        group,
    )


@router.get("/settlements")
def history(selected: Selected, session: Database) -> list[reports.Snapshot]:
    return reports.history(session, selected)


@router.post("/settlements")
def save(selected: Selected, session: Database, data: reports.Save) -> Changed:
    try:
        return Changed(id=reports.save(session, selected, data))
    except reports.ProvisionalRevision:
        raise HTTPException(422, "provisionalRevision") from None
    except reports.StaleReport:
        raise HTTPException(409, "staleReport") from None


@router.post("/settlements/{key}/complete")
def complete(selected: Selected, session: Database, key: UUID) -> Changed:
    snapshot = next(
        (s for s in reports.history(session, selected) if s.id == key), None
    )
    if not snapshot:
        raise LookupError
    if snapshot.status != "open":
        raise ValueError
    session.add(CompletionRow(settlement_id=key, settled_at=utc_now().isoformat()))
    return Changed(id=key)


@router.get("/recommendation")
def recommendation(selected: Selected, session: Database) -> reports.Recommendation:
    return reports.recommendation(session, selected)


@router.get("/refund-candidates")
def refund_candidates(
    selected: Selected, session: Database, day: date, credit: UUID | None = None
) -> list[Line]:
    return reports.refund_candidates(
        session, selected, reports.ledger(session, selected), day, credit
    )
