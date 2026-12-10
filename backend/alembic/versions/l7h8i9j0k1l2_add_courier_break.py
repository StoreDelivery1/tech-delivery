"""add courier lunch break columns

Revision ID: l7h8i9j0k1l2
Revises: k6g7h8i9j0k1
Create Date: 2026-12-10

"""
from alembic import op
import sqlalchemy as sa


revision = "l7h8i9j0k1l2"
down_revision = "k6g7h8i9j0k1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("break_started_at", sa.DateTime(), nullable=True))
    op.add_column(
        "users",
        sa.Column("break_warning_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.execute(
        "UPDATE users SET availability = 'AVAILABLE' WHERE availability = 'ON_BREAK'"
    )
    op.drop_column("users", "break_warning_sent")
    op.drop_column("users", "break_started_at")
