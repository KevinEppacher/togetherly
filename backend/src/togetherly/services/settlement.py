"""Exact EUR responsibilities. Only wire and snapshot values use decimal strings."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from .classification import RuleReference
from .refunds import RefundIssue, Refunds

DEFAULT_MINIMUM = 1000


class Person(BaseModel):
    id: str
    name: str
    paid: str = "0"
    share: str = "0"
    balance: str = "0"


class Line(BaseModel):
    id: str
    day: date
    account: str
    bank: str
    payer: str
    description: str
    counterparty: str
    amount: str
    category: str
    name: str
    system: str | None
    category_source: str
    allocation: str
    allocation_source: str
    conflicts: list[RuleReference] = []
    refund_of: str | None = None
    status: str = "unresolved"
    shares: dict[str, str] = {}
    original_day: date | None = None
    original_amount: str | None = None
    original_payer: str | None = None
    refundable_before: str | None = None
    original_source: str | None = None


class Ranking(BaseModel):
    category: str
    name: str
    system: str | None
    total: str
    paid: dict[str, str]
    basis_points: int


class Coverage(BaseModel):
    account: str
    name: str
    complete: bool
    ranges: list[str]


class Report(BaseModel):
    version: str = ""
    start: date
    end: date
    minimum: str
    members: list[Person]
    lines: list[Line]
    coverage: list[Coverage]
    ranking: list[Ranking]
    gross: str
    included: str
    joint: str
    personal: str
    below: str
    excluded: str
    unresolved: str
    pending: int
    provisional: bool
    debtor: str | None
    creditor: str | None
    reimbursement: str


def split(
    amount: int, payer: str, allocation: str, people: list[str]
) -> dict[str, int]:
    if len(people) != 2 or payer not in people:
        raise ValueError
    if allocation == "payer":
        allocation = payer
    if allocation == "shared":
        return {key: amount // 2 + int(key == payer) * (amount % 2) for key in people}
    if allocation not in people:
        raise ValueError
    return {key: amount if key == allocation else 0 for key in people}


def status(
    line: Line,
    minimum: int,
    internal: bool,
    *,
    possible_refund: bool = False,
    uncertain_transfer: bool = False,
) -> str:
    amount = int(line.amount)
    movement = line.system in ("income", "transfers")
    if internal or not amount or (movement and line.category_source == "manual"):
        return "movement"
    if amount > 0:
        if line.refund_of:
            return "refund"
        if line.allocation == "excluded" and line.allocation_source == "manual":
            return "dismissed"
        if possible_refund:
            return "refundReview"
        return "movement" if movement else "incoming"
    if movement:
        return "movement"
    if -amount < minimum:
        return "below"
    if line.allocation == "excluded" and line.allocation_source == "manual":
        return "excluded"
    sources = (line.category_source, line.allocation_source)
    if any(source.startswith("conflict:") for source in sources):
        return "unresolved"
    if line.allocation == "excluded":
        return "excluded"
    if (
        uncertain_transfer
        and line.allocation_source != "manual"
        and not line.allocation_source.startswith("rule:")
    ):
        return "unresolved"
    if line.system == "unknown" or line.allocation == "unresolved":
        return "unresolved"
    return "shared" if line.allocation == "shared" else "personal"


def allocate(
    lines: list[Line], people: list[str], history: list[Report] | None = None
) -> None:
    expenses = {
        line.id: line for line in lines if line.status in ("shared", "personal")
    }
    refunds = Refunds(lines, history or [])
    for line in expenses.values():
        line.shares = {
            k: str(v)
            for k, v in split(
                -int(line.amount), line.payer, line.allocation, people
            ).items()
        }
    for line in sorted(lines, key=lambda item: (item.day, item.id)):
        if not line.refund_of or line.status == "movement":
            continue
        try:
            origin, before = refunds.balance(
                line.refund_of, line.day, before_id=line.id
            )
            after = before - int(line.amount)
            if after < 0 or int(line.amount) <= 0:
                raise RefundIssue("refundLimit")
        except RefundIssue as error:
            if history is None and str(error) == "refundLimit":
                raise
            line.status = "refundReview"
            continue
        old = split(before, origin.payer, origin.allocation, people)
        new = split(after, origin.payer, origin.allocation, people)
        line.shares = {k: str(new[k] - old[k]) for k in people}
        line.status = "refund"
        line.original_day = origin.day
        line.original_amount = origin.amount
        line.original_payer = origin.payer
        line.original_source = origin.allocation_source
        line.refundable_before = str(before)
        line.allocation = origin.allocation
        line.allocation_source = "refund"
        if line.category_source != "manual":
            line.category, line.name, line.system = (
                origin.category,
                origin.name,
                origin.system,
            )
            line.category_source = "refund"


type Group = Literal["all", "shared", "personal", "unresolved", "excluded", "below"]


def rank(
    lines: list[Line], owner: str = "", account: str = "", group: Group = "all"
) -> list[Ranking]:
    counts: dict[str, dict[str, int]] = {}
    labels = {}
    for line in lines:
        if int(line.amount) >= 0 or line.status == "movement":
            continue
        if owner and line.payer != owner or account and line.account != account:
            continue
        if group not in ("all", line.status) and not (
            group == "excluded" and line.status == "below"
        ):
            continue
        labels[line.category] = line
        paid = counts.setdefault(line.category, {})
        paid[line.payer] = paid.get(line.payer, 0) - int(line.amount)
    gross = sum(sum(row.values()) for row in counts.values())
    result = []
    for key, paid in counts.items():
        total = sum(paid.values())
        result.append(
            Ranking(
                category=key,
                name=labels[key].name,
                system=labels[key].system,
                total=str(total),
                paid={k: str(v) for k, v in paid.items()},
                basis_points=(total * 10000 + gross // 2) // gross,
            )
        )
    return sorted(result, key=lambda r: (-int(r.total), r.category))


def calculate(
    start: date,
    end: date,
    minimum: int,
    people: dict[str, str],
    lines: list[Line],
    coverage: list[Coverage],
    history: list[Report] | None = None,
) -> Report:
    if len(people) != 2 or start > end:
        raise ValueError
    lines = [line.model_copy(update={"shares": {}}) for line in lines]
    allocate(lines, list(people), history)
    period = [line for line in lines if start <= line.day <= end]
    included = [line for line in period if line.shares]
    members = []
    for key, name in people.items():
        paid = sum(-int(line.amount) for line in included if line.payer == key)
        share = sum(int(line.shares[key]) for line in included)
        members.append(
            Person(
                id=key,
                name=name,
                paid=str(paid),
                share=str(share),
                balance=str(paid - share),
            )
        )
    net = sum(-int(line.amount) for line in included)
    joint = sum(-int(line.amount) for line in included if line.allocation == "shared")

    def total(kind: str) -> str:
        return str(sum(abs(int(line.amount)) for line in period if line.status == kind))

    pending = sum(line.status in ("unresolved", "refundReview") for line in period)
    ranking = rank(period)
    return Report(
        start=start,
        end=end,
        minimum=str(minimum),
        members=members,
        lines=period,
        coverage=coverage,
        ranking=ranking,
        gross=str(sum(int(r.total) for r in ranking)),
        included=str(net),
        joint=str(joint),
        personal=str(net - joint),
        below=total("below"),
        excluded=total("excluded"),
        unresolved=total("unresolved"),
        pending=pending,
        provisional=bool(
            pending or not coverage or not all(c.complete for c in coverage)
        ),
        debtor=next((m.id for m in members if int(m.balance) < 0), None),
        creditor=next((m.id for m in members if int(m.balance) > 0), None),
        reimbursement=str(max(int(m.balance) for m in members)),
    )
