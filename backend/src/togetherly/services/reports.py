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
from .refunds import MerchantEvidence, RefundIssue, Refunds
from .settlement import (
    DEFAULT_MINIMUM,
    Coverage,
    Line,
    Report,
    allocate,
    calculate,
    status,
)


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
        .order_by(
            TransactionRow.booking_date,
            TransactionRow.amount_minor > 0,
            TransactionRow.id,
        )
    )
    lines = []
    merchants = MerchantEvidence()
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
            line,
            limit,
            internal,
            possible_refund=merchants.possible(line, text, tx.counterparty_iban),
            uncertain_transfer=uncertain,
        )
        if tx.amount_minor < 0 and line.status != "movement":
            merchants.record(line, tx.counterparty_iban)
        sources = (line.category_source, line.allocation_source)
        if any(source.startswith("conflict:") for source in sources):
            if candidates is None:
                from .decisions import rules

                candidates = {**rules(session, home)}
            line.conflicts = conflict_details(line, candidates)
        lines.append(line)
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
    report = calculate(
        start,
        end,
        minimum(session, home),
        people,
        lines,
        coverage(session, home, start, end, lines),
        finalized(session, home),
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


def financial_history(snapshots: list[Snapshot]) -> list[Snapshot]:
    """Follow legacy provisional revisions back to the last valid report."""
    by_id = {s.id: s for s in snapshots}
    result = {}
    for head in snapshots:
        if head.status == "superseded":
            continue
        current = head
        while current.report.provisional and current.previous:
            current = by_id[current.previous]
        if not current.report.provisional:
            result[current.id] = current
    return list(result.values())


def finalized(session: Session, home: UUID) -> list[Report]:
    return [s.report for s in financial_history(history(session, home))]


class Period(BaseModel):
    start: date
    end: date


class ReviewLine(Line):
    correction: Period | None = None


def review(session: Session, home: UUID) -> list[ReviewLine]:
    lines = ledger(session, home)
    members = [str(m.id) for m in repo.residents(session, home)]
    reports = finalized(session, home)
    if len(members) == 2:
        allocate(lines, members, reports)
    periods = {
        saved.id: Period(start=report.start, end=report.end)
        for report in reports
        for saved in report.lines
        if int(saved.amount) > 0
    }
    return [
        ReviewLine(**line.model_dump(), correction=periods.get(line.id))
        for line in sorted(lines, key=lambda x: -abs(int(x.amount)))
    ]


def refund_candidates(
    session: Session,
    home: UUID,
    lines: list[Line],
    day: date,
    credit: UUID | None = None,
) -> list[Line]:
    refunds = Refunds(lines, finalized(session, home))
    selected = refunds.live.get(str(credit))
    if credit and (
        not selected
        or selected.day != day
        or int(selected.amount) <= 0
        or selected.status == "movement"
    ):
        return []
    result = []
    for line in lines:
        if line.day > day or int(line.amount) >= 0:
            continue
        try:
            origin, remaining = refunds.available(
                line.id, day, [selected] if selected else []
            )
        except RefundIssue:
            continue
        if remaining > 0:
            result.append(
                origin.model_copy(update={"refundable_before": str(remaining)})
            )
    return sorted(result, key=lambda x: x.day, reverse=True)


class ProvisionalRevision(Exception):
    pass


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
    snapshots = history(session, home)
    if report.provisional and any(
        not s.report.provisional
        and s.report.start == data.start
        and s.report.end == data.end
        for s in snapshots
    ):
        raise ProvisionalRevision
    active = [s for s in snapshots if s.status != "superseded"]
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
        financial_history(history(session, home)),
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
