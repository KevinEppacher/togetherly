from datetime import date
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BaseModel, Field

from togetherly.models import Category, category_key, utc_now
from togetherly.persistence import repositories as repo
from togetherly.persistence.models import (
    CategoryRow,
    CompletionRow,
    ExpenseSettingsRow,
    RuleRow,
)
from togetherly.services import decisions, reports
from togetherly.services.classification import Rule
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


class SavedRule(Rule):
    id: UUID


@router.get("/rules")
def list_rules(selected: Selected, session: Database) -> list[SavedRule]:
    return [
        SavedRule(id=key, **rule.model_dump())
        for key, rule in decisions.rules(session, selected).items()
    ]


class RuleEdit(BaseModel):
    source: UUID | None = None
    id: UUID | None = None
    rule: Rule
    apply: bool = False


@router.post("/rules")
def save_rule(selected: Selected, session: Database, data: RuleEdit) -> Changed:
    rule = data.rule
    decisions.validate(session, selected, rule.category_id, rule.allocation, rule)
    key = data.id or uuid4()
    if data.id and key not in decisions.rules(session, selected):
        raise LookupError
    session.merge(
        RuleRow(id=key, household_id=selected, definition=rule.model_dump_json())
    )
    if data.source and not repo.get_transaction(session, selected, data.source):
        raise LookupError
    if data.source and rule.active and not data.apply:
        decisions.classify(
            session, selected, reapply=True, only=rule, source_id=data.source
        )
    if data.apply and rule.active:
        decisions.classify(session, selected, reapply=True, only=rule)
    return Changed(id=key)


@router.post("/rules/{key}/remove")
def remove_rule(selected: Selected, session: Database, key: UUID) -> Changed:
    row = session.get(RuleRow, key)
    if not row or row.household_id != selected:
        raise LookupError
    session.delete(row)
    return Changed(id=key)


@router.post("/rules/preview")
def preview(selected: Selected, session: Database, rule: Rule) -> list[Line]:
    decisions.validate(session, selected, rule.category_id, rule.allocation, rule)
    return [
        line
        for line in reports.ledger(session, selected)
        if rule.matches(
            line.description, line.counterparty, UUID(line.account), UUID(line.payer)
        )
    ]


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
    decisions.decide(
        session, selected, data.ids, data.category_id, data.allocation, data.refund_of
    )
    return Changed(id=selected)


@router.get("/review")
def review(selected: Selected, session: Database) -> list[Line]:
    return sorted(reports.ledger(session, selected), key=lambda x: -abs(int(x.amount)))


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
    return Changed(id=reports.save(session, selected, data))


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
