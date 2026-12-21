"""financial_schema

Revision ID: 0001
Revises:
Create Date: 2026-12-21 11:18:44.766330

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "households",
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("default_currency", sa.String(), nullable=False),
        sa.Column("timezone", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("default_currency = 'EUR'"),
        sa.CheckConstraint("length(trim(name)) > 0"),
        sa.CheckConstraint("length(trim(timezone)) > 0"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "users",
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("preferred_locale", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("preferred_locale IN ('en','de-AT')"),
        sa.CheckConstraint("length(trim(display_name)) > 0"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "categories",
        sa.Column("household_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("normalized_name", sa.String(), nullable=False),
        sa.Column("system_key", sa.String(), nullable=True),
        sa.Column("is_active", sa.Boolean(create_constraint=True), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("length(normalized_name)>0"),
        sa.CheckConstraint("length(trim(name)) > 0"),
        sa.CheckConstraint("system_key IS NULL OR length(system_key)>0"),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("household_id", "normalized_name"),
        sa.UniqueConstraint("household_id", "system_key"),
        sa.UniqueConstraint("id", "household_id"),
    )
    op.create_table(
        "household_members",
        sa.Column("household_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["households.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("household_id", "user_id"),
    )
    op.create_table(
        "bank_accounts",
        sa.Column("household_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("bank_provider", sa.String(), nullable=False),
        sa.Column("iban", sa.String(), nullable=True),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("is_active", sa.Boolean(create_constraint=True), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("bank_provider IN ('george','raiffeisen')"),
        sa.CheckConstraint("currency = 'EUR'"),
        sa.CheckConstraint(
            "iban IS NULL OR (length(iban)>0 AND iban NOT GLOB '*[^A-Z0-9]*')"
        ),
        sa.CheckConstraint("length(trim(display_name)) > 0"),
        sa.ForeignKeyConstraint(
            ["household_id", "owner_id"],
            ["household_members.household_id", "household_members.user_id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("household_id", "iban"),
        sa.UniqueConstraint("id", "bank_provider"),
        sa.UniqueConstraint("id", "household_id"),
    )
    op.create_table(
        "import_batches",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("bank_provider", sa.String(), nullable=False),
        sa.Column("file_sha256", sa.String(), nullable=False),
        sa.Column("imported_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "length(file_sha256)=64 AND file_sha256 NOT GLOB '*[^0-9a-f]*'"
        ),
        sa.ForeignKeyConstraint(
            ["account_id", "bank_provider"],
            ["bank_accounts.id", "bank_accounts.bank_provider"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", "file_sha256"),
        sa.UniqueConstraint("id", "account_id"),
    )
    op.create_table(
        "transactions",
        sa.Column("household_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("import_batch_id", sa.Uuid(), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("source_timestamp", sa.String(), nullable=True),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("counterparty_name", sa.String(), nullable=True),
        sa.Column("counterparty_iban", sa.String(), nullable=True),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("source_reference", sa.String(), nullable=True),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("currency = 'EUR'"),
        sa.CheckConstraint("typeof(amount_minor)='integer'"),
        sa.ForeignKeyConstraint(
            ["account_id", "household_id"],
            ["bank_accounts.id", "bank_accounts.household_id"],
        ),
        sa.ForeignKeyConstraint(
            ["category_id", "household_id"],
            ["categories.id", "categories.household_id"],
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "account_id"],
            ["import_batches.id", "import_batches.account_id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_transaction_account_date",
        "transactions",
        ["account_id", "booking_date", "id"],
        unique=False,
    )
    op.create_index(
        "ix_transaction_household_date",
        "transactions",
        ["household_id", "booking_date", "id"],
        unique=False,
    )
    op.execute("""
        CREATE TRIGGER protect_transaction_facts
        BEFORE UPDATE OF id, household_id, account_id, import_batch_id, booking_date,
          value_date, source_timestamp, amount_minor, currency, counterparty_name,
          counterparty_iban, description, source_reference, created_at ON transactions
        BEGIN
          SELECT RAISE(ABORT, 'Imported facts cannot be changed');
        END
    """)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_transaction_household_date", table_name="transactions")
    op.drop_index("ix_transaction_account_date", table_name="transactions")
    op.drop_table("transactions")
    op.drop_table("import_batches")
    op.drop_table("bank_accounts")
    op.drop_table("household_members")
    op.drop_table("categories")
    op.drop_table("users")
    op.drop_table("households")
