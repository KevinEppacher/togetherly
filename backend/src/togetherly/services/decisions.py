from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from togetherly.models import Category
from togetherly.persistence import repositories as repo
from togetherly.persistence.models import (
    AccountRow,
    CategoryRow,
    DecisionRow,
    ExpenseSettingsRow,
    RuleRow,
    TransactionRow,
)

from .classification import CATALOG, Rule, normalize, resolve, suggest
from .refunds import RefundIssue, Refunds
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


def unknown_category(session: Session, home: UUID) -> UUID | None:
    return session.scalar(
        select(CategoryRow.id).where(
            CategoryRow.household_id == home, CategoryRow.system_key == "unknown"
        )
    )


def rule_outcomes(rule: Rule, unknown: UUID | None) -> Rule:
    # Older editors required a category even for allocation-only rules.
    if unknown and rule.category_id == unknown:
        return rule.model_copy(update={"category_id": None})
    return rule


def rules(session: Session, home: UUID) -> dict[UUID, Rule]:
    rows = session.scalars(
        select(RuleRow).where(RuleRow.household_id == home).order_by(RuleRow.id)
    )
    unknown = unknown_category(session, home)
    return {
        r.id: rule_outcomes(Rule.model_validate_json(r.definition), unknown)
        for r in rows
    }


def matching(rule: Rule, tx: TransactionRow, account: AccountRow) -> bool:
    return rule.applies(
        tx.description,
        tx.counterparty_name or "",
        account.id,
        account.owner_id,
        tx.amount_minor,
    )


def copy_decision(decision: DecisionRow) -> DecisionRow:
    return DecisionRow(
        transaction_id=decision.transaction_id,
        category_id=decision.category_id,
        category_source=decision.category_source,
        allocation=decision.allocation,
        allocation_source=decision.allocation_source,
        refund_of=decision.refund_of,
    )


def outcome(decision: DecisionRow) -> tuple[UUID, str, str, str]:
    return (
        decision.category_id,
        decision.category_source,
        decision.allocation,
        decision.allocation_source,
    )


def classify(
    session: Session,
    home: UUID,
    *,
    ids: set[UUID] | None = None,
    batch: UUID | None = None,
    reapply: bool = False,
    only: tuple[Rule, ...] = (),
    unresolved: bool = False,
    simulation: list[Rule] | None = None,
) -> dict[UUID, DecisionRow]:
    projected: dict[UUID, DecisionRow] = {}
    if simulation is None:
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
        for r in (rules(session, home).values() if simulation is None else simulation)
        if r.active and (r.category_id is None or r.category_id in enabled)
    ]
    query = (
        select(TransactionRow, DecisionRow)
        .outerjoin(DecisionRow, DecisionRow.transaction_id == TransactionRow.id)
        .where(TransactionRow.household_id == home)
    )
    if ids is not None:
        query = query.where(TransactionRow.id.in_(ids))
    if batch:
        query = query.where(TransactionRow.import_batch_id == batch)
    if not reapply:
        query = query.where(DecisionRow.transaction_id.is_(None))
    for tx, decision in session.execute(query):
        account = accounts[tx.account_id]
        if only and not any(matching(r, tx, account) for r in only):
            continue
        if (
            unresolved
            and decision
            and decision.allocation != "unresolved"
            and decision.category_id != categories["unknown"]
        ):
            continue
        if (
            decision
            and decision.category_source == decision.allocation_source == "manual"
        ):
            continue
        matches = [r for r in active if matching(r, tx, account)]
        key = suggest(
            normalize((tx.counterparty_name or "") + " " + tx.description),
            tx.amount_minor,
            tx.counterparty_iban in ibans,
        )
        fallback = categories.get(key, categories["unknown"])
        if simulation is not None:
            if decision:
                draft = copy_decision(decision)
                apply_matches(
                    draft, matches, fallback, categories["unknown"], account.owner_id
                )
                if outcome(draft) != outcome(decision):
                    projected[tx.id] = draft
            continue
        if not decision:
            decision = DecisionRow(transaction_id=tx.id)
            session.add(decision)
            if tx.category_id:
                decision.category_id, decision.category_source = (
                    tx.category_id,
                    "manual",
                )
        apply_matches(
            decision, matches, fallback, categories["unknown"], account.owner_id
        )

    return projected


def apply_matches(
    decision: DecisionRow,
    matches: list[Rule],
    fallback: UUID,
    unknown: UUID,
    payer: UUID,
) -> None:
    if decision.category_source != "manual":
        cat, source = resolve(matches, "category_id", str(fallback))
        decision.category_id = unknown if source.startswith("conflict:") else UUID(cat)
        decision.category_source = source
    if decision.allocation_source != "manual":
        value, source = resolve(matches, "allocation", "unresolved", str(payer))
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
        "payer",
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


def selected_rows(session: Session, home: UUID, ids: set[UUID]) -> list[DecisionRow]:
    if not ids:
        raise ValueError
    rows = session.scalars(
        select(DecisionRow)
        .join(TransactionRow, TransactionRow.id == DecisionRow.transaction_id)
        .where(TransactionRow.household_id == home, TransactionRow.id.in_(ids))
    ).all()
    if len(rows) != len(ids):
        raise LookupError
    return list(rows)


def reset(session: Session, home: UUID, ids: set[UUID], field: str) -> None:
    for row in selected_rows(session, home, ids):
        if field in ("both", "category") and row.category_source == "manual":
            row.category_source = "automatic"
        if (
            field in ("both", "allocation")
            and row.allocation_source == "manual"
            and not row.refund_of
        ):
            row.allocation_source = "automatic"
    classify(session, home, ids=ids, reapply=True)


def decide(
    session: Session,
    home: UUID,
    ids: set[UUID],
    category: UUID | None,
    allocation: str | None,
    refund: UUID | None,
) -> None:
    from .reports import finalized, ledger

    validate(session, home, category, allocation)
    if not ids or not (category or allocation or refund):
        raise ValueError
    rows = selected_rows(session, home, ids)
    if refund:
        lines = ledger(session, home)
        credits = [x for x in lines if UUID(x.id) in ids]
        refunds = Refunds(lines, finalized(session, home))
        _, remaining = refunds.available(
            str(refund), min(x.day for x in credits), credits
        )
        if sum(int(x.amount) for x in credits) > remaining:
            raise RefundIssue("refundLimit")
    elif allocation and allocation != "excluded" and any(d.refund_of for d in rows):
        raise RefundIssue("refundLinked")
    for d in rows:
        if category:
            d.category_id, d.category_source = category, "manual"
        if refund or allocation:
            d.refund_of = refund
            d.allocation, d.allocation_source = allocation or "unresolved", "manual"
