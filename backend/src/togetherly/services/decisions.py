from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from togetherly.models import Category
from togetherly.persistence import repositories as repo
from togetherly.persistence.models import (
    AccountRow,
    DecisionRow,
    ExpenseSettingsRow,
    RuleRow,
    TransactionRow,
)

from .classification import CATALOG, Rule, normalize, resolve, suggest
from .settlement import DEFAULT_MINIMUM


def seed(session: Session, home: UUID) -> None:
    if session.get(ExpenseSettingsRow, home) is None:
        session.add(ExpenseSettingsRow(household_id=home, minimum=str(DEFAULT_MINIMUM)))
    existing = repo.categories(session, home)
    keys = {c.system_key for c in existing}
    names = {c.name.casefold().strip() for c in existing}
    for key in CATALOG:
        if key in keys:
            continue
        name = key
        while name in names:
            name += "_"
        repo.create_category(
            session, Category(household_id=home, name=name, system_key=key)
        )


def rules(session: Session, home: UUID) -> dict[UUID, Rule]:
    rows = session.scalars(
        select(RuleRow).where(RuleRow.household_id == home).order_by(RuleRow.id)
    )
    return {r.id: Rule.model_validate_json(r.definition) for r in rows}


def matching(rule: Rule, tx: TransactionRow, account: AccountRow) -> bool:
    return rule.matches(
        tx.description, tx.counterparty_name or "", account.id, account.owner_id
    )


def classify(
    session: Session,
    home: UUID,
    *,
    batch: UUID | None = None,
    reapply: bool = False,
    only: Rule | None = None,
    source_id: UUID | None = None,
    unresolved: bool = False,
) -> None:
    seed(session, home)
    catalog = repo.categories(session, home)
    enabled = {c.id for c in catalog if c.is_active}
    categories = {
        c.system_key: c.id for c in catalog if c.is_active or c.system_key == "unknown"
    }
    accounts = {
        a.id: a
        for a in session.scalars(
            select(AccountRow).where(AccountRow.household_id == home)
        )
    }
    ibans = {a.iban for a in accounts.values() if a.iban}
    active = [
        r
        for r in rules(session, home).values()
        if r.active and r.category_id in enabled
    ]
    query = (
        select(TransactionRow, DecisionRow)
        .outerjoin(DecisionRow, DecisionRow.transaction_id == TransactionRow.id)
        .where(TransactionRow.household_id == home)
    )
    if source_id:
        query = query.where(TransactionRow.id == source_id)
    if batch:
        query = query.where(TransactionRow.import_batch_id == batch)
    if not reapply:
        query = query.where(DecisionRow.transaction_id.is_(None))
    for tx, decision in session.execute(query):
        account = accounts[tx.account_id]
        if only and not matching(only, tx, account):
            continue
        if (
            unresolved
            and decision
            and decision.allocation != "unresolved"
            and decision.category_id != categories["unknown"]
        ):
            continue
        matches = [r for r in active if matching(r, tx, account)]
        key = suggest(
            normalize((tx.counterparty_name or "") + " " + tx.description),
            tx.amount_minor,
            tx.counterparty_iban in ibans,
        )
        fallback = categories.get(key, categories["unknown"])
        if not decision:
            decision = DecisionRow(transaction_id=tx.id)
            session.add(decision)
            if tx.category_id:
                decision.category_id, decision.category_source = (
                    tx.category_id,
                    "manual",
                )
        if decision.category_source != "manual":
            cat, source = resolve(matches, "category_id", str(fallback))
            decision.category_id = (
                categories["unknown"] if source.startswith("conflict:") else UUID(cat)
            )
            decision.category_source = source
        if decision.allocation_source != "manual":
            value, source = resolve(matches, "allocation", "unresolved")
            if source != "unresolved" or not matches or not decision.allocation:
                decision.allocation, decision.allocation_source = value, source


def validate(
    session: Session,
    home: UUID,
    category: UUID | None,
    allocation: str | None,
    rule: Rule | None = None,
) -> None:
    members = {str(m.id) for m in repo.residents(session, home)}
    if category:
        item = repo.get_category(session, home, category)
        if not item or not item.is_active:
            raise ValueError
    if allocation is not None and allocation not in {
        "shared",
        "unresolved",
        "excluded",
        *members,
    }:
        raise ValueError
    if rule:
        if rule.member_id and (rule.account_id or str(rule.member_id) not in members):
            raise ValueError
        if rule.account_id and not repo.get_account(session, home, rule.account_id):
            raise ValueError


def decide(
    session: Session,
    home: UUID,
    ids: set[UUID],
    category: UUID | None,
    allocation: str | None,
    refund: UUID | None,
) -> None:
    from .reports import ledger

    validate(session, home, category, allocation)
    if not ids or not (category or allocation or refund):
        raise ValueError
    rows = session.scalars(
        select(DecisionRow)
        .join(TransactionRow, TransactionRow.id == DecisionRow.transaction_id)
        .where(TransactionRow.household_id == home, TransactionRow.id.in_(ids))
    ).all()
    if len(rows) != len(ids):
        raise LookupError
    if refund:
        lines = ledger(session, home)
        origin = next((x for x in lines if x.id == str(refund)), None)
        if not origin or origin.status not in ("personal", "shared"):
            raise ValueError
        corrections = [
            x for x in lines if UUID(x.id) in ids or x.refund_of == str(refund)
        ]
        if any(
            int(x.amount) <= 0 or x.day < origin.day or x.status == "movement"
            for x in corrections
        ):
            raise ValueError
        if sum(int(x.amount) for x in corrections) > -int(origin.amount):
            raise ValueError
    for d in rows:
        if category:
            d.category_id, d.category_source = category, "manual"
        if refund or allocation:
            d.refund_of = refund
            d.allocation, d.allocation_source = allocation or "unresolved", "manual"
