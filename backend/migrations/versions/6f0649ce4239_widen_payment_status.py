"""widen payment_status ("partially_refunded" is 18 characters; PostgreSQL enforces VARCHAR length)

Revision ID: 6f0649ce4239
Revises: fe88458eccbc
Create Date: 2026-12-02 16:44:20.119204
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '6f0649ce4239'
down_revision: Union[str, None] = 'fe88458eccbc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # batch mode so the same migration works on SQLite (table copy) and PostgreSQL (ALTER COLUMN)
    with op.batch_alter_table('orders') as batch_op:
        batch_op.alter_column('payment_status', existing_type=sa.VARCHAR(length=16), type_=sa.String(length=24),
                              existing_nullable=False)


def downgrade() -> None:
    with op.batch_alter_table('orders') as batch_op:
        batch_op.alter_column('payment_status', existing_type=sa.String(length=24), type_=sa.VARCHAR(length=16),
                              existing_nullable=False)
