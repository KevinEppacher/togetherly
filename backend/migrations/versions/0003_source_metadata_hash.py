"""Add an immutable optional source discriminator without backfilling history."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "transactions",
        sa.Column(
            "source_metadata_hash",
            sa.String(),
            sa.CheckConstraint(
                "source_metadata_hash IS NULL OR (typeof(source_metadata_hash)='text' "
                "AND length(source_metadata_hash)=64 AND instr(source_metadata_hash, char(0))=0 "
                "AND source_metadata_hash NOT GLOB '*[^0-9a-f]*')",
                name="ck_source_metadata_hash",
            ),
        ),
    )
    op.execute("""
        CREATE TRIGGER protect_source_metadata_hash
        BEFORE UPDATE OF source_metadata_hash ON transactions
        BEGIN
          SELECT RAISE(ABORT, 'Imported facts cannot be changed');
        END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER protect_source_metadata_hash")
    op.drop_column("transactions", "source_metadata_hash")
