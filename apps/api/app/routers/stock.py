from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_merchant_id
from ..models import LOW_STOCK_THRESHOLD, Product, StockMovement
from ..schemas import (
    StockCounts,
    StockList,
    StockMovementList,
    StockSummary,
    StockUpdateIn,
    StockUpdateOut,
)

router = APIRouter(prefix="/api/stock", tags=["stock"])

SortKey = Literal["priority", "stock_asc", "stock_desc", "name", "name_desc", "value_desc", "value_asc"]
StatusFilter = Literal["all", "in", "low", "out"]

LOW = LOW_STOCK_THRESHOLD


def _filter_conds(merchant_id: int, q: str, category: str) -> list:
    conds: list = [Product.merchant_id == merchant_id]
    term = q.strip()
    if term:
        pattern = f"%{term}%"
        conds.append(
            or_(
                Product.name.ilike(pattern),
                Product.brand.ilike(pattern),
                Product.category.ilike(pattern),
            )
        )
    if category and category != "All":
        conds.append(Product.category == category)
    return conds


def _status_cond(status: str):
    if status == "out":
        return Product.stock <= 0
    if status == "low":
        return (Product.stock > 0) & (Product.stock <= LOW)
    if status == "in":
        return Product.stock > LOW
    return None


@router.get("", response_model=StockList)
def list_stock(
    q: str = "",
    category: str = "All",
    status: StatusFilter = "all",
    sort: SortKey = "priority",
    page: int = Query(1, ge=1),
    per: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    base = _filter_conds(merchant_id, q, category)
    status_cond = _status_cond(status)
    conds = base + ([status_cond] if status_cond is not None else [])

    total = db.scalar(select(func.count()).select_from(Product).where(*conds)) or 0
    pages = max(1, (total + per - 1) // per)
    page = min(page, pages)

    # Tab counts respect search + category (not the active status tab)
    crow = db.execute(
        select(
            func.count(),
            func.count().filter(Product.stock > LOW),
            func.count().filter((Product.stock > 0) & (Product.stock <= LOW)),
            func.count().filter(Product.stock <= 0),
        ).where(*base)
    ).one()
    counts = StockCounts(all=crow[0] or 0, in_stock=crow[1] or 0, low=crow[2] or 0, out=crow[3] or 0)

    # Summary cards always reflect the whole catalogue
    srow = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Product.stock), 0),
            func.count().filter((Product.stock > 0) & (Product.stock <= LOW)),
            func.count().filter(Product.stock <= 0),
            func.coalesce(func.sum(Product.price * Product.stock), 0),
        ).where(Product.merchant_id == merchant_id)
    ).one()
    summary = StockSummary(
        products=srow[0] or 0,
        units=int(srow[1] or 0),
        low=srow[2] or 0,
        out=srow[3] or 0,
        value=int(srow[4] or 0),
        low_threshold=LOW,
    )

    priority = case((Product.stock <= 0, 0), (Product.stock <= LOW, 1), else_=2)
    order_map = {
        "priority": (priority, Product.stock.asc(), Product.id.desc()),
        "stock_asc": (Product.stock.asc(), Product.id.desc()),
        "stock_desc": (Product.stock.desc(), Product.id.desc()),
        "name": (func.lower(Product.name).asc(), Product.id.desc()),
        "name_desc": (func.lower(Product.name).desc(), Product.id.desc()),
        "value_desc": ((Product.price * Product.stock).desc(), Product.id.desc()),
        "value_asc": ((Product.price * Product.stock).asc(), Product.id.desc()),
    }
    items = db.scalars(
        select(Product).where(*conds).order_by(*order_map[sort]).offset((page - 1) * per).limit(per)
    ).all()
    categories = db.scalars(
        select(Product.category)
        .where(Product.merchant_id == merchant_id, Product.category != "")
        .distinct()
        .order_by(Product.category)
    ).all()

    return StockList(
        items=list(items),
        total=total,
        page=page,
        per=per,
        pages=pages,
        counts=counts,
        summary=summary,
        categories=list(categories),
    )


@router.get("/movements", response_model=StockMovementList)
def list_movements(
    product_id: int | None = None,
    page: int = Query(1, ge=1),
    per: int = Query(8, ge=1, le=50),
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    conds: list = [StockMovement.merchant_id == merchant_id]
    if product_id is not None:
        conds.append(StockMovement.product_id == product_id)
    total = db.scalar(select(func.count()).select_from(StockMovement).where(*conds)) or 0
    pages = max(1, (total + per - 1) // per)
    page = min(page, pages)
    items = db.scalars(
        select(StockMovement)
        .where(*conds)
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        .offset((page - 1) * per)
        .limit(per)
    ).all()
    return StockMovementList(items=list(items), total=total, page=page, per=per, pages=pages)


@router.patch("/{product_id}", response_model=StockUpdateOut)
def update_stock(
    product_id: int,
    payload: StockUpdateIn,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    product = db.execute(
        select(Product).where(Product.id == product_id, Product.merchant_id == merchant_id)
    ).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    before = int(product.stock or 0)
    new = payload.stock
    movement = None
    if new != before:
        product.stock = new
        movement = StockMovement(
            merchant_id=merchant_id,
            product_id=product.id,
            product_name=product.name,
            delta=new - before,
            stock_before=before,
            stock_after=new,
            note=payload.note,
        )
        db.add(movement)
    db.commit()
    db.refresh(product)
    if movement is not None:
        db.refresh(movement)
    return StockUpdateOut(product=product, movement=movement)
