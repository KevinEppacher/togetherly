"""Local suggestions and independent, scoped allocation decisions."""

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

CATALOG = [
    "housing",
    "energy",
    "insurance",
    "groceries",
    "communication",
    "transportation",
    "restaurants",
    "pets",
    "shopping",
    "entertainment",
    "travel",
    "healthcare",
    "subscriptions",
    "income",
    "transfers",
    "other",
    "unknown",
]
MERCHANTS = {
    "groceries": ("billa", "spar", "eurospar", "interspar", "hofer", "lidl"),
    "restaurants": ("lieferando", "foodora"),
    "shopping": ("amazon", "amzn"),
    "energy": ("wien energie", "energie steiermark", "evn", "verbund", "energie ag"),
    "insurance": ("uniqa", "wiener städtische", "generali", "allianz", "versicherung"),
    "communication": ("magenta telekom", "a1 telekom"),
    "housing": ("miete", "rent"),
    "transportation": ("öbb", "wiener linien"),
    "pets": ("fressnapf",),
    "subscriptions": ("netflix", "spotify"),
}


def normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def contains_word(text: str, phrase: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))


def movement(text: str, amount: int) -> str | None:
    if amount > 0 and any(
        contains_word(text, x) for x in ("gehalt", "lohn", "salary", "pension")
    ):
        return "income"
    if any(
        contains_word(text, x)
        for x in ("eigenübertrag", "umbuchung", "internal transfer")
    ):
        return "transfers"
    return None


def suggest(text: str, amount: int, internal: bool) -> str:
    if internal:
        return "transfers"
    if kind := movement(text, amount):
        return kind
    for key, terms in MERCHANTS.items():
        if any(contains_word(text, term) for term in terms):
            return key
    return "unknown"


class Rule(BaseModel, extra="forbid"):
    name: str = Field(default="", max_length=150)
    field: Literal["both", "description", "counterparty"] = "both"
    mode: Literal["exact", "contains"] = "contains"
    pattern: str = Field(max_length=500)
    category_id: UUID | None = None
    allocation: str = "unresolved"
    account_id: UUID | None = None
    member_id: UUID | None = None
    active: bool = True

    minimum: str | None = Field(default=None, pattern=r"^(0|[1-9][0-9]{0,18})$")
    maximum: str | None = Field(default=None, pattern=r"^(0|[1-9][0-9]{0,18})$")

    @model_validator(mode="after")
    def check_range(self) -> "Rule":
        if not self.name.strip():
            self.name = self.pattern.strip()[:150]
        if self.minimum and self.maximum and int(self.minimum) > int(self.maximum):
            raise ValueError("Minimum exceeds maximum")
        return self

    def in_range(self, amount: int) -> bool:
        return (self.minimum is None or abs(amount) >= int(self.minimum)) and (
            self.maximum is None or abs(amount) <= int(self.maximum)
        )

    def keyword(self, description: str, counterparty: str) -> bool:
        pattern = normalize(self.pattern)
        for field, value in (
            ("description", description),
            ("counterparty", counterparty),
        ):
            if self.field in ("both", field):
                text = normalize(value)
                matched = text == pattern if self.mode == "exact" else pattern in text
                if matched:
                    return True
        return False

    @field_validator("pattern")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not normalize(value):
            raise ValueError
        return value

    def matches(
        self, description: str, counterparty: str, account: UUID, member: UUID
    ) -> bool:
        if (
            self.account_id
            and self.account_id != account
            or self.member_id
            and self.member_id != member
        ):
            return False
        return self.keyword(description, counterparty)

    @property
    def signature(self) -> tuple[object, ...]:
        return (
            normalize(self.pattern),
            self.mode,
            self.field,
            self.account_id,
            self.member_id,
            self.minimum,
            self.maximum,
            self.category_id,
            self.allocation,
        )

    def applies(
        self,
        description: str,
        counterparty: str,
        account: UUID,
        member: UUID,
        amount: int,
    ) -> bool:
        return self.in_range(amount) and self.matches(
            description, counterparty, account, member
        )

    @property
    def priority(self) -> tuple[int, bool]:
        return (
            2 if self.account_id else 1 if self.member_id else 0,
            self.minimum is not None or self.maximum is not None,
        )


class RuleReference(Rule):
    id: UUID | None


def winning_rules(
    matches: list[Rule], field: Literal["category_id", "allocation"]
) -> list[Rule]:
    candidates = [
        r for r in matches if r.active and getattr(r, field) not in (None, "unresolved")
    ]
    if not candidates:
        return []
    priority = max(r.priority for r in candidates)
    return [r for r in candidates if r.priority == priority]


def resolve(
    matches: list[Rule],
    field: Literal["category_id", "allocation"],
    fallback: str,
    payer: str = "",
) -> tuple[str, str]:
    winners = winning_rules(matches, field)
    if not winners:
        return fallback, "automatic" if field == "category_id" else "unresolved"
    values = {str(getattr(r, field)) for r in winners}
    names = ", ".join(sorted({r.name for r in winners}))
    if field == "allocation" and values == {"payer", payer}:
        return "payer", "rule:" + names
    if len(values) > 1:
        return fallback, "conflict:" + names
    return values.pop(), "rule:" + names
