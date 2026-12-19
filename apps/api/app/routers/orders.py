from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import get_merchant_id
from ..models import ORDER_STATUSES, Order
from ..schemas import OrderCounts, OrderList, OrderOut, OrderStatusUpdate, OrderSummary

router = APIRouter(prefix="/api/orders", tags=["orders"])

SortKey = Literal["newest", "oldest", "total_desc", "total_asc"]
StatusFilter = Literal["all", "pending", "confirmed", "shipped", "delivered", "cancelled", "returned"]

SORT_MAP = {
    "newest": (Order.created_at.desc(), Order.id.desc()),
    "oldest": (Order.created_at.asc(), Order.id.asc()),
    "total_desc": (Order.total.desc(), Order.id.desc()),
    "total_asc": (Order.total.asc(), Order.id.desc()),
}


def _search_conds(merchant_id: int, q: str) -> list:
    conds: list = [Order.merchant_id == merchant_id]
    term = q.strip()
    if term:
        pattern = f"%{term}%"
        conds.append(
            or_(
                Order.order_no.ilike(pattern),
                Order.customer_name.ilike(pattern),
                Order.customer_phone.ilike(pattern),
                Order.city.ilike(pattern),
            )
        )
    return conds


def _get_or_404(db: Session, order_id: int, merchant_id: int) -> Order:
    order = db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.id == order_id, Order.merchant_id == merchant_id)
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("", response_model=OrderList)
def list_orders(
    q: str = "",
    status: StatusFilter = "all",
    sort: SortKey = "newest",
    page: int = Query(1, ge=1),
    per: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    q_conds = _search_conds(merchant_id, q)
    conds = q_conds + ([Order.status == status] if status != "all" else [])

    total = db.scalar(select(func.count()).select_from(Order).where(*conds)) or 0
    pages = max(1, (total + per - 1) // per)
    page = min(page, pages)

    count_map = {s: 0 for s in ORDER_STATUSES}
    for st, cnt in db.execute(
        select(Order.status, func.count()).where(*q_conds).group_by(Order.status)
    ).all():
        if st in count_map:
            count_map[st] = cnt
    counts = OrderCounts(all=sum(count_map.values()), **count_map)

    row = db.execute(
        select(
            func.count().filter(Order.status == "pending"),
            func.count().filter(Order.status == "confirmed"),
            func.count().filter(Order.status == "shipped"),
            func.count().filter(Order.status == "delivered"),
            func.coalesce(func.sum(Order.total).filter(Order.status == "delivered"), 0),
            func.count().filter(Order.status.in_(("cancelled", "returned"))),
        ).where(Order.merchant_id == merchant_id)
    ).one()
    summary = OrderSummary(
        needs_action=row[0] or 0,
        to_ship=row[1] or 0,
        in_courier=row[2] or 0,
        delivered=row[3] or 0,
        revenue=int(row[4] or 0),
        cancelled_returned=row[5] or 0,
    )

    items = db.scalars(
        select(Order)
        .options(selectinload(Order.items))
        .where(*conds)
        .order_by(*SORT_MAP[sort])
        .offset((page - 1) * per)
        .limit(per)
    ).all()

    return OrderList(
        items=list(items), total=total, page=page, per=per, pages=pages, counts=counts, summary=summary
    )


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    return _get_or_404(db, order_id, merchant_id)


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    order = _get_or_404(db, order_id, merchant_id)
    order.status = payload.status
    db.commit()
    return _get_or_404(db, order_id, merchant_id)
