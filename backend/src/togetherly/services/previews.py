from uuid import UUID

from sqlalchemy.orm import Session

from togetherly.persistence import repositories as repo

from . import decisions, expense_rules, reports
from .classification import Rule, normalize, winning_rules
from .settlement import Line, split


class Match(Line):
    duplicate_of: UUID | None = None
    evaluation: str
    description_hit: str
    counterparty_hit: str


def highlight(rule: Rule, field: str, text: str) -> str:
    if rule.field not in ("both", field):
        return ""
    keyword = normalize(rule.pattern)
    value = normalize(text)
    start = value.find(keyword)
    if start < 0 or (rule.mode == "exact" and value != keyword):
        return ""
    positions = []
    for i, c in enumerate(text):
        if c.isspace():
            if i and not text[i - 1].isspace():
                positions.append(i)
        else:
            positions.extend([i] * len(c.casefold()))
    return text[positions[start] : positions[start + len(keyword) - 1] + 1]


def evaluation(rule: Rule, line: Line, others: list[Rule]) -> str:
    if not rule.active:
        return "inactive"
    if not rule.matches(
        line.description, line.counterparty, UUID(line.account), UUID(line.payer)
    ):
        return "outsideScope"
    if not rule.in_range(int(line.amount)):
        return "outsideRange"
    if line.status in (
        "below",
        "movement",
        "incoming",
        "dismissed",
        "refundReview",
        "refund",
    ):
        return line.status
    sources = (line.category_source, line.allocation_source)
    if any(source.startswith("conflict:") for source in sources):
        return "conflicting"
    matches = [rule] + [
        r
        for r in others
        if r.applies(
            line.description,
            line.counterparty,
            UUID(line.account),
            UUID(line.payer),
            int(line.amount),
        )
    ]
    category = line.category_source != "manual" and rule in winning_rules(
        matches, "category_id"
    )
    allocation = line.allocation_source != "manual" and rule in winning_rules(
        matches, "allocation"
    )
    if category or allocation:
        return "effective"
    return "manual" if "manual" in sources else "precedenceLost"


def preview(session: Session, home: UUID, rule: Rule, key: UUID | None) -> list[Match]:
    rule = decisions.rule_outcomes(rule, decisions.unknown_category(session, home))
    existing = decisions.rules(session, home)
    if key and key not in existing:
        raise LookupError
    duplicate = expense_rules.duplicate(existing, key, rule)
    if duplicate:
        key = duplicate
        rule = existing[key]
    previous = existing.pop(key, None) if key else None
    others = list(existing.values())
    candidates: dict[UUID | None, Rule] = {**existing, key: rule}
    projected = decisions.classify(
        session,
        home,
        reapply=True,
        only=(rule, previous) if previous else (rule,),
        simulation=list(candidates.values()),
    )
    names = [str(m.id) for m in repo.residents(session, home)]
    rows = []
    for line in reports.ledger(session, home, projected, candidates):
        if not rule.keyword(line.description, line.counterparty):
            continue
        reason = evaluation(rule, line, others)
        if reason == "effective":
            unchanged = UUID(line.id) not in projected
            was_active = (
                previous
                and previous.active
                and previous.applies(
                    line.description,
                    line.counterparty,
                    UUID(line.account),
                    UUID(line.payer),
                    int(line.amount),
                )
            )
            reason = "alreadyApplied" if unchanged and was_active else "wouldApply"
        if (
            reason in ("alreadyApplied", "wouldApply")
            and line.status in ("personal", "shared")
            and len(names) == 2
        ):
            line.shares = {
                k: str(v)
                for k, v in split(
                    -int(line.amount), line.payer, line.allocation, names
                ).items()
            }
        rows.append(
            Match(
                **line.model_dump(),
                evaluation=reason,
                duplicate_of=duplicate,
                description_hit=highlight(rule, "description", line.description),
                counterparty_hit=highlight(rule, "counterparty", line.counterparty),
            )
        )
    return sorted(rows, key=lambda x: -abs(int(x.amount)))
