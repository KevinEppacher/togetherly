"""Local suggestions and independent, scoped allocation decisions."""

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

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
    name: str = Field(max_length=150)
    field: Literal["description", "counterparty"]
    mode: Literal["exact", "contains"]
    pattern: str = Field(max_length=500)
    category_id: UUID
    allocation: str = "unresolved"
    account_id: UUID | None = None
    member_id: UUID | None = None
    active: bool = True

    @field_validator("name", "pattern")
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
        value = normalize(description if self.field == "description" else counterparty)
        pattern = normalize(self.pattern)
        return value == pattern if self.mode == "exact" else pattern in value

    @property
    def priority(self) -> int:
        return 2 if self.account_id else 1 if self.member_id else 0


def resolve(
    matches: list[Rule], field: Literal["category_id", "allocation"], fallback: str
) -> tuple[str, str]:
    candidates = [
        r
        for r in matches
        if r.active and (field != "allocation" or r.allocation != "unresolved")
    ]
    if not candidates:
        return fallback, "automatic" if field == "category_id" else "unresolved"
    priority = max(r.priority for r in candidates)
    winners = [r for r in candidates if r.priority == priority]
    values = {str(getattr(r, field)) for r in winners}
    names = ", ".join(sorted(r.name for r in winners))
    if len(values) > 1:
        return fallback, "conflict:" + names
    return values.pop(), "rule:" + names
