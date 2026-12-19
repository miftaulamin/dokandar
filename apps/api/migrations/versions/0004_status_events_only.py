"""keep only order-status events in orders.events

Revision ID: 0004_status_events_only
Revises: 0003_order_details
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004_status_events_only"
down_revision: Union[str, None] = "0003_order_details"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATUS_LABELS = (
    "Order placed",
    "Order confirmed",
    "Marked as shipped",
    "Delivered — COD collected",
    "Order cancelled",
    "Parcel returned",
)


def upgrade() -> None:
    labels = ", ".join("'" + label.replace("'", "''") + "'" for label in STATUS_LABELS)
    op.execute(
        f"""
        UPDATE orders o
        SET events = COALESCE((
            SELECT jsonb_agg(e ORDER BY ord)
            FROM jsonb_array_elements(o.events) WITH ORDINALITY AS t(e, ord)
            WHERE e->>'label' IN ({labels})
        ), '[]'::jsonb)
        WHERE jsonb_array_length(o.events) > 0
        """
    )


def downgrade() -> None:
    # Data cleanup only; removed audit entries cannot be restored.
    pass
