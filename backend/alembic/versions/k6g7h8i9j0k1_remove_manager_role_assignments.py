"""remove legacy manager role assignments

Revision ID: k6g7h8i9j0k1
Revises: j5f6g7h8i9j0
Create Date: 2026-11-28
"""

from alembic import op
import sqlalchemy as sa


revision = "k6g7h8i9j0k1"
down_revision = "j5f6g7h8i9j0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "role_migration_legacy_managers",
        sa.Column("user_id", sa.Integer(), primary_key=True),
    )
    op.execute(
        """
        INSERT INTO role_migration_legacy_managers (user_id)
        SELECT id FROM users WHERE role = 'MANAGER'
        """
    )
    op.execute("UPDATE users SET role = 'SELLER' WHERE role = 'MANAGER'")
    op.alter_column(
        "users",
        "role",
        existing_type=sa.String(length=7),
        type_=sa.String(length=20),
        existing_nullable=False,
    )


def downgrade() -> None:
    new_role_assignment = op.get_bind().execute(
        sa.text(
            """
            SELECT role
            FROM users
            WHERE role IN ('SENIOR_SELLER', 'DEPUTY_SENIOR_SELLER')
            LIMIT 1
            """
        )
    ).first()
    if new_role_assignment is not None:
        raise RuntimeError(
            "Cannot downgrade while SENIOR_SELLER or DEPUTY_SENIOR_SELLER "
            "assignments exist; reassign them to SELLER first."
        )

    op.execute(
        """
        UPDATE users
        SET role = 'MANAGER'
        WHERE id IN (SELECT user_id FROM role_migration_legacy_managers)
        """
    )
    op.drop_table("role_migration_legacy_managers")
    op.alter_column(
        "users",
        "role",
        existing_type=sa.String(length=20),
        type_=sa.String(length=7),
        existing_nullable=False,
    )
