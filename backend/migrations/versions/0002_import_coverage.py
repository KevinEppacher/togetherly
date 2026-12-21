"""Preserve unverified source dates and explicitly declared complete coverage."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("secondary_date", sa.Date()))
    op.add_column("import_batches", sa.Column("coverage_start", sa.Date()))
    op.add_column(
        "import_batches",
        sa.Column(
            "coverage_end",
            sa.Date(),
            sa.CheckConstraint(
                "(coverage_start IS NULL AND coverage_end IS NULL) OR "
                "(coverage_start IS NOT NULL AND coverage_end IS NOT NULL AND coverage_start <= coverage_end)",
                name="ck_complete_coverage",
            ),
        ),
    )
    op.execute("""
        CREATE TRIGGER protect_secondary_date BEFORE UPDATE OF secondary_date ON transactions
        BEGIN
          SELECT RAISE(ABORT, 'Imported facts cannot be changed');
        END
    """)
    op.execute("""
        CREATE TRIGGER protect_import_coverage BEFORE UPDATE OF coverage_start, coverage_end ON import_batches
        BEGIN
          SELECT RAISE(ABORT, 'Import coverage cannot be changed');
        END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER protect_import_coverage")
    op.execute("DROP TRIGGER protect_secondary_date")
    op.drop_column("import_batches", "coverage_end")
    op.drop_column("import_batches", "coverage_start")
    op.drop_column("transactions", "secondary_date")
