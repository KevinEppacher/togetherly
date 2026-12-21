"""Household rules and decisions, frozen reports and separate completion records."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def household(primary: bool = False) -> sa.Column:
    return sa.Column(
        "household_id",
        sa.Uuid,
        sa.ForeignKey("households.id"),
        primary_key=primary,
        nullable=False,
    )


def required(name: str) -> sa.Column:
    return sa.Column(name, sa.String, nullable=False)


def upgrade() -> None:
    op.create_table("expense_settings", household(True), required("minimum"))
    op.create_table(
        "expense_rules",
        sa.Column("id", sa.Uuid, primary_key=True),
        household(),
        required("definition"),
    )
    op.create_table(
        "expense_decisions",
        sa.Column(
            "transaction_id",
            sa.Uuid,
            sa.ForeignKey("transactions.id"),
            primary_key=True,
        ),
        sa.Column(
            "category_id", sa.Uuid, sa.ForeignKey("categories.id"), nullable=False
        ),
        required("category_source"),
        required("allocation"),
        required("allocation_source"),
        sa.Column("refund_of", sa.Uuid, sa.ForeignKey("transactions.id")),
    )
    op.create_table(
        "settlements",
        sa.Column("id", sa.Uuid, primary_key=True),
        household(),
        required("created_at"),
        sa.Column("start", sa.Date, nullable=False),
        sa.Column("end", sa.Date, nullable=False),
        sa.Column("previous", sa.Uuid, sa.ForeignKey("settlements.id"), unique=True),
        required("report"),
    )
    op.create_table(
        "settlement_completions",
        sa.Column(
            "settlement_id", sa.Uuid, sa.ForeignKey("settlements.id"), primary_key=True
        ),
        required("settled_at"),
    )
    for table in ("settlements", "settlement_completions"):
        for action in ("UPDATE", "DELETE"):
            op.execute(f"""CREATE TRIGGER freeze_{table}_{action} BEFORE {action} ON {table}
            BEGIN SELECT RAISE(ABORT,'immutable settlement'); END""")


def downgrade() -> None:
    for table in (
        "settlement_completions",
        "settlements",
        "expense_decisions",
        "expense_rules",
        "expense_settings",
    ):
        op.drop_table(table)
