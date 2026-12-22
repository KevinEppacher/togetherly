"""Rule mutations and reclassification share the request's reserved SQLite writer."""

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from togetherly.persistence import repositories as repo
from togetherly.persistence.models import RuleRow, TransactionRow

from . import decisions
from .classification import Rule


class SavedRule(Rule):
    id: UUID
    duplicate_of: UUID | None = None
    count: int


class DuplicateRule(Exception):
    def __init__(self, key: UUID) -> None:
        self.key = key
        super().__init__("duplicateRule")


def overview(session: Session, home: UUID, source: UUID | None) -> list[SavedRule]:
    origin = repo.get_transaction(session, home, source) if source else None
    if source and not origin:
        raise LookupError
    existing = decisions.rules(session, home)
    if not existing:
        return []
    text = session.execute(
        select(TransactionRow.description, TransactionRow.counterparty_name).where(
            TransactionRow.household_id == home
        )
    ).all()
    canonical: dict[tuple[object, ...], UUID] = {}
    result = []
    for key, rule in sorted(existing.items(), key=lambda item: not item[1].active):
        first = canonical.setdefault(rule.signature, key)
        if origin and not rule.keyword(
            origin.description, origin.counterparty_name or ""
        ):
            continue
        count = sum(
            rule.keyword(description, merchant or "") for description, merchant in text
        )
        result.append(
            SavedRule(
                id=key,
                duplicate_of=first if first != key else None,
                count=count,
                **rule.model_dump(),
            )
        )
    return result


def duplicate(existing: dict[UUID, Rule], key: UUID | None, rule: Rule) -> UUID | None:
    previous = existing.get(key) if key else None
    unchanged = previous and previous.signature == rule.signature
    for other_id, other in sorted(
        existing.items(), key=lambda item: not item[1].active
    ):
        if other_id == key or other.signature != rule.signature:
            continue
        if not unchanged or (
            previous and not previous.active and rule.active and other.active
        ):
            return other_id
    return None


def save(
    session: Session, home: UUID, rule: Rule, key: UUID | None, source: UUID | None
) -> UUID:
    rule = decisions.rule_outcomes(rule, decisions.unknown_category(session, home))
    decisions.validate(session, home, rule.category_id, rule.allocation, rule)
    existing = decisions.rules(session, home)
    previous = existing.get(key) if key else None
    if key and not previous:
        raise LookupError
    if rule.active and not rule.category_id and rule.allocation == "unresolved":
        raise ValueError
    if source and not repo.get_transaction(session, home, source):
        raise LookupError
    if other := duplicate(existing, key, rule):
        raise DuplicateRule(other)
    key = key or uuid4()
    session.merge(RuleRow(id=key, household_id=home, definition=rule.model_dump_json()))
    decisions.classify(
        session, home, reapply=True, only=(rule, previous) if previous else (rule,)
    )
    return key


def remove(session: Session, home: UUID, key: UUID) -> None:
    row = session.get(RuleRow, key)
    if not row or row.household_id != home:
        raise LookupError
    previous = Rule.model_validate_json(row.definition)
    session.delete(row)
    decisions.classify(session, home, reapply=True, only=(previous,))
