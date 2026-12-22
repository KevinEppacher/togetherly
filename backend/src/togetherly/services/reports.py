import hashlib
import json
from datetime import date, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from togetherly.models import utc_now
from togetherly.persistence import repositories as repo
from togetherly.persistence.models import (
    BatchRow,
    CompletionRow,
    DecisionRow,
    ExpenseSettingsRow,
    SettlementRow,
    TransactionRow,
)

from .classification import (
    Rule,
    RuleReference,
    contains_word,
    movement,
    normalize,
    winning_rules,
)
from .settlement import DEFAULT_MINIMUM, Coverage, Line, Report, calculate, status


def minimum(session: Session, home: UUID) -> int:
    row = session.get(ExpenseSettingsRow, home)
    return int(row.minimum) if row else DEFAULT_MINIMUM


def conflict_details(line: Line, rules: dict[UUID | None, Rule]) -> list[RuleReference]:
    matches = {
        key: r
        for key, r in rules.items()
        if r.active
        and r.applies(
            line.description,
            line.counterparty,
            UUID(line.account),
            UUID(line.payer),
            int(line.amount),
        )
    }
    winners = []
    if line.category_source.startswith("conflict:"):
        winners.extend(winning_rules(list(matches.values()), "category_id"))
    if line.allocation_source.startswith("conflict:"):
        winners.extend(winning_rules(list(matches.values()), "allocation"))
    return [
        RuleReference(id=key, **rule.model_dump())
        for key, rule in matches.items()
        if rule in winners
    ]


def ledger(
    session: Session,
    home: UUID,
    projected: dict[UUID, DecisionRow] | None = None,
    candidates: dict[UUID | None, Rule] | None = None,
) -> list[Line]:
    limit = minimum(session, home)
    banks = {a.id: a for a in repo.accounts(session, home)}
    ibans = {a.iban for a in banks.values() if a.iban}
    categories = {c.id: c for c in repo.categories(session, home)}
    rows = session.execute(
        select(TransactionRow, DecisionRow)
        .join(DecisionRow, DecisionRow.transaction_id == TransactionRow.id)
        .where(TransactionRow.household_id == home)
        .order_by(TransactionRow.booking_date, TransactionRow.id)
    )
    lines = []
    for tx, d in rows:
        if projected:
            d = projected.get(tx.id, d)
        bank = banks[tx.account_id]
        category = categories[d.category_id]
        text = normalize((tx.counterparty_name or "") + " " + tx.description)
        internal = (
            tx.counterparty_iban in ibans or movement(text, tx.amount_minor) is not None
        )
        uncertain = any(
            contains_word(text, term)
            for term in ("überweisung", "transfer", "übertrag")
        )
        refund = any(
            word in text
            for word in (
                "rückgabe",
                "refund",
                "erstattung",
                "retoure",
                "rückzahlung",
                "storno",
                "gutschrift",
            )
        )
        line = Line(
            id=str(tx.id),
            day=tx.booking_date,
            account=str(bank.id),
            bank=bank.display_name,
            payer=str(bank.owner_id),
            description=tx.description,
            counterparty=tx.counterparty_name or "",
            amount=str(tx.amount_minor),
            category=str(category.id),
            name=category.name,
            system=category.system_key,
            category_source=d.category_source,
            allocation=d.allocation,
            allocation_source=d.allocation_source,
            refund_of=str(d.refund_of) if d.refund_of else None,
        )
        line.status = status(
            line, limit, internal, possible_refund=refund, uncertain_transfer=uncertain
        )
        sources = (line.category_source, line.allocation_source)
        if any(source.startswith("conflict:") for source in sources):
            if candidates is None:
                from .decisions import rules

                candidates = {**rules(session, home)}
            line.conflicts = conflict_details(line, candidates)
        lines.append(line)
    included = {x.id for x in lines if x.status in ("shared", "personal")}
    for line in lines:
        if line.status == "refund" and line.refund_of not in included:
            line.status = "refundReview"
    return lines


def coverage(
    session: Session, home: UUID, start: date, end: date, lines: list[Line]
) -> list[Coverage]:
    accounts = [
        a
        for a in repo.accounts(session, home)
        if a.is_active
        or any(l.account == str(a.id) and start <= l.day <= end for l in lines)
    ]
    result = []
    for account in accounts:
        batches = session.scalars(
            select(BatchRow)
            .where(
                BatchRow.account_id == account.id,
                BatchRow.coverage_start <= end,
                BatchRow.coverage_end >= start,
            )
            .order_by(BatchRow.coverage_start)
        )
        until = start.toordinal() - 1
        ranges = []
        for batch in batches:
            if batch.coverage_start and batch.coverage_end:
                ranges.append(f"{batch.coverage_start} – {batch.coverage_end}")
                if batch.coverage_start.toordinal() <= until + 1:
                    until = max(until, batch.coverage_end.toordinal())
        result.append(
            Coverage(
                account=str(account.id),
                name=account.display_name,
                complete=until >= end.toordinal(),
                ranges=ranges,
            )
        )
    for member in repo.residents(session, home):
        if not any(a.owner_id == member.id for a in accounts):
            result.append(
                Coverage(
                    account="", name=member.display_name, complete=False, ranges=[]
                )
            )
    return result


def live(session: Session, home: UUID, start: date, end: date) -> Report:
    lines = ledger(session, home)
    people = {str(m.id): m.display_name for m in repo.residents(session, home)}
    prior = [s for s in history(session, home) if s.status in ("settled", "open")]
    lines = historical_origins(lines, prior, start)
    report = calculate(
        start,
        end,
        minimum(session, home),
        people,
        lines,
        coverage(session, home, start, end, lines),
    )

    report.version = hashlib.sha256(
        json.dumps(report.model_dump(mode="json"), sort_keys=True).encode()
    ).hexdigest()
    return report


class Snapshot(BaseModel):
    id: UUID
    created: str
    previous: UUID | None
    settled_at: str | None
    status: str
    report: Report


def history(session: Session, home: UUID) -> list[Snapshot]:
    rows = session.execute(
        select(SettlementRow, CompletionRow)
        .outerjoin(CompletionRow)
        .where(SettlementRow.household_id == home)
        .order_by(SettlementRow.created_at.desc(), SettlementRow.id)
    ).all()
    replaced = {r.previous for r, _ in rows}
    result = []
    for row, completion in rows:
        report = Report.model_validate_json(row.report)
        state = (
            "superseded"
            if row.id in replaced
            else "settled"
            if completion
            else "provisional"
            if report.provisional
            else "open"
        )
        result.append(
            Snapshot(
                id=row.id,
                created=row.created_at,
                previous=row.previous,
                settled_at=completion.settled_at if completion else None,
                status=state,
                report=report,
            )
        )
    return result


def refund_origin(line: Line, prior: list[Snapshot]) -> Line:
    periods = [s for s in prior if s.report.start <= line.day <= s.report.end]
    if not periods:
        return line
    if len(periods) == 1:
        for saved in periods[0].report.lines:
            if saved.id == line.id:
                return saved
    return line.model_copy(update={"status": "unresolved", "shares": {}})


def refund_candidates(
    session: Session, home: UUID, lines: list[Line], day: date
) -> list[Line]:
    prior = [
        s
        for s in history(session, home)
        if s.status in ("settled", "open") and s.report.end < day
    ]
    result = []
    for line in lines:
        if line.day <= day and int(line.amount) < 0:
            origin = refund_origin(line, prior)
            if origin.status in ("personal", "shared"):
                result.append(origin)
    return sorted(result, key=lambda x: x.day, reverse=True)


def historical_origins(
    lines: list[Line], prior: list[Snapshot], start: date
) -> list[Line]:
    origins = {x.refund_of for x in lines if x.day >= start and x.refund_of}
    return [
        refund_origin(line, prior) if line.id in origins and line.day < start else line
        for line in lines
    ]


class StaleReport(Exception):
    pass


class Save(BaseModel):
    version: str
    start: date
    end: date
    previous: UUID | None = None
    accept_provisional: bool = False
    accept_overlap: bool = False


def save(session: Session, home: UUID, data: Save) -> UUID:
    report = live(session, home, data.start, data.end)
    if data.version != report.version:
        raise StaleReport
    active = [s for s in history(session, home) if s.status != "superseded"]
    if data.previous and not any(
        s.id == data.previous
        and s.report.start == data.start
        and s.report.end == data.end
        for s in active
    ):
        raise ValueError
    if not data.previous and any(
        s.report.start == data.start and s.report.end == data.end for s in active
    ):
        raise ValueError
    overlaps = any(
        s.id != data.previous
        and s.report.start <= data.end
        and s.report.end >= data.start
        for s in active
    )
    if (
        overlaps
        and not data.accept_overlap
        or report.provisional
        and not data.accept_provisional
    ):
        raise ValueError
    key = uuid4()
    session.add(
        SettlementRow(
            id=key,
            household_id=home,
            start=data.start,
            end=data.end,
            created_at=utc_now().isoformat(),
            previous=data.previous,
            report=report.model_dump_json(),
        )
    )
    return key


class Recommendation(BaseModel):
    start: date
    end: date
    last: UUID | None


def recommendation(session: Session, home: UUID) -> Recommendation:
    household = repo.get_household(session, home)
    if not household:
        raise LookupError
    today = utc_now().astimezone(ZoneInfo(household.timezone)).date()
    latest = max(
        (s for s in history(session, home) if s.status in ("settled", "open")),
        key=lambda s: s.report.end,
        default=None,
    )
    first = session.scalar(
        select(func.min(TransactionRow.booking_date)).where(
            TransactionRow.household_id == home
        )
    )
    start = (
        latest.report.end + timedelta(days=1)
        if latest and latest.report.end < date.max
        else min(first or today.replace(day=1), today)
    )
    return Recommendation(start=start, end=today, last=latest.id if latest else None)
