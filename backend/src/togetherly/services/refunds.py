"""Reconcile each credit against earlier finalized periods, in booking order."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import TYPE_CHECKING

from .classification import normalize

if TYPE_CHECKING:
    from .settlement import Line, Report


class MerchantEvidence:
    def __init__(self) -> None:
        self.names: set[str] = set()
        self.ibans: set[str] = set()

    def record(self, line: Line, iban: str | None) -> None:
        generic = {
            "transfer",
            "überweisung",
            "zahlung",
            "payment",
            "lastschrift",
            "card payment",
            "pos",
            "übertrag",
        }
        for label in (line.description, line.counterparty):
            name = normalize(label)
            if name not in generic and sum(c.isalpha() for c in name) >= 3:
                self.names.add(name)
        if iban:
            self.ibans.add(iban)

    def possible(self, line: Line, text: str, iban: str | None) -> bool:
        if int(line.amount) <= 0 or line.system in ("income", "transfers"):
            return False
        return (
            any(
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
            or bool(iban and iban in self.ibans)
            or any(
                normalize(label) in self.names
                for label in (line.description, line.counterparty)
            )
            or line.system != "unknown"
            or line.allocation_source.startswith("rule:")
        )


class RefundIssue(ValueError):
    def __init__(self, code: str = "refundHistory"):
        super().__init__(code)


class Refunds:
    def __init__(self, lines: list[Line], history: list[Report]):
        self.live = {x.id: x for x in lines}
        self.periods = [
            (r.start, r.end, {x.id: x for x in r.lines})
            for r in history
            if not r.provisional
        ]
        self.links: dict[str, dict[str, Line]] = defaultdict(dict)
        for group in [*(p[2] for p in self.periods), self.live]:
            for x in group.values():
                if x.refund_of:
                    self.links[x.refund_of][x.id] = self.live.get(x.id, x)

    def effective(self, line: Line, day: date) -> Line:
        periods = [
            rows for start, end, rows in self.periods if start <= line.day <= end < day
        ]
        if not periods:
            return line
        saved = periods[0].get(line.id)
        if (
            len(periods) != 1
            or not saved
            or (saved.amount, saved.day, saved.payer)
            != (line.amount, line.day, line.payer)
        ):
            raise RefundIssue()
        return saved

    def available(self, key: str, day: date, credits: list[Line]) -> tuple[Line, int]:
        for credit in credits:
            if int(credit.amount) <= 0 or credit.status == "movement":
                raise RefundIssue()
            frozen = self.effective(credit, date.max)
            # An explicit link can correct a missed credit, never redirect a saved refund.
            if frozen is not credit and frozen.refund_of not in (None, key):
                raise RefundIssue()
        return self.balance(key, day, omit=frozenset(x.id for x in credits))

    def balance(
        self,
        key: str,
        day: date,
        *,
        before_id: str | None = None,
        omit: frozenset[str] = frozenset(),
    ) -> tuple[Line, int]:
        line = self.live.get(key)
        if not line or line.day > day or int(line.amount) >= 0:
            raise RefundIssue()
        origin = self.effective(line, day)
        if origin.status not in ("shared", "personal"):
            raise RefundIssue()
        remaining = -int(origin.amount)
        for credit in sorted(self.links[key].values(), key=lambda x: (x.day, x.id)):
            if before_id and (credit.day, credit.id) >= (day, before_id):
                continue
            if credit.id in omit:
                continue
            # Assignments also reserve later linked credits, including frozen ones.
            saved = self.effective(credit, day if before_id else date.max)
            if saved.refund_of != key:
                if credit.refund_of == key:
                    raise RefundIssue()
                continue
            if saved is not credit and (
                any((self.live[i].day, i) < (saved.day, saved.id) for i in omit)
                or saved.status != "refund"
                or saved.original_amount != origin.amount
                or saved.original_payer != origin.payer
                or saved.original_day != origin.day
                or saved.allocation != origin.allocation
                or saved.refundable_before != str(remaining)
            ):
                raise RefundIssue()
            if (
                int(saved.amount) <= 0
                or saved.day < origin.day
                or saved.status == "movement"
            ):
                raise RefundIssue()
            remaining -= int(saved.amount)
        if remaining < 0:
            raise RefundIssue("refundLimit")
        return origin, remaining
