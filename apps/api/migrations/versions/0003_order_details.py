"""order detail page fields: paid_amount, merchant_note, events

Revision ID: 0003_order_details
Revises: 0002_orders
Create Date: 2026-12-20

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_order_details"
down_revision: Union[str, None] = "0002_orders"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("paid_amount", sa.Integer(), server_default="0", nullable=False))
    op.add_column(
        "orders", sa.Column("merchant_note", sa.Text(), server_default=sa.text("''"), nullable=False)
    )
    op.add_column(
        "orders",
        sa.Column(
            "events",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("orders", "events")
    op.drop_column("orders", "merchant_note")
    op.drop_column("orders", "paid_amount")
