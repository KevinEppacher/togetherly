from datetime import date
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Row:
    id: Mapped[UUID] = mapped_column(primary_key=True)


class Editable(Row):
    created_at: Mapped[str]
    updated_at: Mapped[str]


class UserRow(Editable, Base):
    __tablename__ = "users"
    display_name: Mapped[str]
    preferred_locale: Mapped[str]
    __table_args__ = (
        CheckConstraint("length(trim(display_name)) > 0"),
        CheckConstraint("preferred_locale IN ('en','de-AT')"),
    )


class HouseholdRow(Editable, Base):
    __tablename__ = "households"
    name: Mapped[str]
    default_currency: Mapped[str]
    timezone: Mapped[str]
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0"),
        CheckConstraint("default_currency = 'EUR'"),
        CheckConstraint("length(trim(timezone)) > 0"),
    )


class MemberRow(Row, Base):
    __tablename__ = "household_members"
    household_id: Mapped[UUID] = mapped_column(ForeignKey("households.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[str]
    __table_args__ = (UniqueConstraint("household_id", "user_id"),)


class AccountRow(Editable, Base):
    __tablename__ = "bank_accounts"
    household_id: Mapped[UUID]
    owner_id: Mapped[UUID]
    display_name: Mapped[str]
    bank_provider: Mapped[str]
    iban: Mapped[str | None]
    currency: Mapped[str]
    is_active: Mapped[bool] = mapped_column(Boolean(create_constraint=True))
    __table_args__ = (
        ForeignKeyConstraint(
            ["household_id", "owner_id"],
            ["household_members.household_id", "household_members.user_id"],
        ),
        UniqueConstraint("household_id", "iban"),
        UniqueConstraint("id", "bank_provider"),
        UniqueConstraint("id", "household_id"),
        CheckConstraint("length(trim(display_name)) > 0"),
        CheckConstraint("bank_provider IN ('george','raiffeisen')"),
        CheckConstraint(
            "iban IS NULL OR (length(iban)>0 AND iban NOT GLOB '*[^A-Z0-9]*')"
        ),
        CheckConstraint("currency = 'EUR'"),
    )


class CategoryRow(Editable, Base):
    __tablename__ = "categories"
    household_id: Mapped[UUID] = mapped_column(ForeignKey("households.id"))
    name: Mapped[str]
    normalized_name: Mapped[str]
    system_key: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(Boolean(create_constraint=True))
    __table_args__ = (
        UniqueConstraint("household_id", "normalized_name"),
        UniqueConstraint("household_id", "system_key"),
        UniqueConstraint("id", "household_id"),
        CheckConstraint("length(trim(name)) > 0"),
        CheckConstraint("length(normalized_name)>0"),
        CheckConstraint("system_key IS NULL OR length(system_key)>0"),
    )


class BatchRow(Row, Base):
    __tablename__ = "import_batches"
    account_id: Mapped[UUID]
    bank_provider: Mapped[str]
    file_sha256: Mapped[str]
    imported_at: Mapped[str]
    coverage_start: Mapped[date | None]
    coverage_end: Mapped[date | None]
    __table_args__ = (
        CheckConstraint(
            "(coverage_start IS NULL AND coverage_end IS NULL) OR "
            "(coverage_start IS NOT NULL AND coverage_end IS NOT NULL AND coverage_start <= coverage_end)",
            name="ck_complete_coverage",
        ),
        ForeignKeyConstraint(
            ["account_id", "bank_provider"],
            ["bank_accounts.id", "bank_accounts.bank_provider"],
        ),
        UniqueConstraint("account_id", "file_sha256"),
        UniqueConstraint("id", "account_id"),
        CheckConstraint(
            "length(file_sha256)=64 AND file_sha256 NOT GLOB '*[^0-9a-f]*'"
        ),
    )


class TransactionRow(Row, Base):
    __tablename__ = "transactions"
    household_id: Mapped[UUID]
    account_id: Mapped[UUID]
    import_batch_id: Mapped[UUID]
    booking_date: Mapped[date]
    secondary_date: Mapped[date | None]
    value_date: Mapped[date | None]
    source_timestamp: Mapped[str | None]
    amount_minor: Mapped[int]
    currency: Mapped[str]
    counterparty_name: Mapped[str | None]
    counterparty_iban: Mapped[str | None]
    description: Mapped[str]
    source_reference: Mapped[str | None]
    source_metadata_hash: Mapped[str | None]
    category_id: Mapped[UUID | None]
    created_at: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "household_id"],
            ["bank_accounts.id", "bank_accounts.household_id"],
        ),
        ForeignKeyConstraint(
            ["import_batch_id", "account_id"],
            ["import_batches.id", "import_batches.account_id"],
        ),
        ForeignKeyConstraint(
            ["category_id", "household_id"],
            ["categories.id", "categories.household_id"],
        ),
        CheckConstraint("typeof(amount_minor)='integer'"),
        CheckConstraint(
            "source_metadata_hash IS NULL OR (typeof(source_metadata_hash)='text' "
            "AND length(source_metadata_hash)=64 AND instr(source_metadata_hash, char(0))=0 "
            "AND source_metadata_hash NOT GLOB '*[^0-9a-f]*')",
            name="ck_source_metadata_hash",
        ),
        CheckConstraint("currency = 'EUR'"),
        Index("ix_transaction_account_date", "account_id", "booking_date", "id"),
        Index("ix_transaction_household_date", "household_id", "booking_date", "id"),
    )


class ExpenseSettingsRow(Base):
    __tablename__ = "expense_settings"
    household_id: Mapped[UUID] = mapped_column(
        ForeignKey("households.id"), primary_key=True
    )
    minimum: Mapped[str]


class RuleRow(Row, Base):
    __tablename__ = "expense_rules"
    household_id: Mapped[UUID] = mapped_column(ForeignKey("households.id"))
    definition: Mapped[str]


class DecisionRow(Base):
    __tablename__ = "expense_decisions"
    transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("transactions.id"), primary_key=True
    )
    category_id: Mapped[UUID] = mapped_column(ForeignKey("categories.id"))
    category_source: Mapped[str]
    allocation: Mapped[str]
    allocation_source: Mapped[str]
    refund_of: Mapped[UUID | None] = mapped_column(ForeignKey("transactions.id"))


class SettlementRow(Row, Base):
    __tablename__ = "settlements"
    household_id: Mapped[UUID] = mapped_column(ForeignKey("households.id"))
    created_at: Mapped[str]
    start: Mapped[date]
    end: Mapped[date]
    previous: Mapped[UUID | None] = mapped_column(
        ForeignKey("settlements.id"), unique=True
    )
    report: Mapped[str]


class CompletionRow(Base):
    __tablename__ = "settlement_completions"
    settlement_id: Mapped[UUID] = mapped_column(
        ForeignKey("settlements.id"), primary_key=True
    )
    settled_at: Mapped[str]
