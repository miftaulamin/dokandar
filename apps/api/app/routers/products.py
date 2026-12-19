from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_merchant_id
from ..models import Product
from ..schemas import (
    BulkAction,
    BulkResult,
    ProductCreate,
    ProductList,
    ProductOut,
    StatusUpdate,
    slugify,
)

router = APIRouter(prefix="/api/products", tags=["products"])

SORT_COLUMNS = {
    "name": Product.name,
    "price": Product.price,
    "stock": Product.stock,
    "status": Product.status,
    "category": Product.category,
}


def _get_or_404(db: Session, product_id: int, merchant_id: int) -> Product:
    product = db.execute(
        select(Product).where(Product.id == product_id, Product.merchant_id == merchant_id)
    ).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


def _unique_slug(db: Session, merchant_id: int, base: str, exclude_id: int | None = None) -> str:
    base = slugify(base)
    slug, n = base, 2
    while True:
        stmt = select(Product.id).where(Product.merchant_id == merchant_id, Product.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Product.id != exclude_id)
        if db.execute(stmt).first() is None:
            return slug
        slug = f"{base}-{n}"
        n += 1


@router.get("", response_model=ProductList)
def list_products(
    q: str = "",
    category: str = "All",
    status: Literal["all", "published", "draft"] = "all",
    sort: Literal["default", "name", "price", "stock", "status", "category"] = "default",
    direction: Literal["asc", "desc"] = Query("asc", alias="dir"),
    page: int = Query(1, ge=1),
    per: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    query = select(Product).where(Product.merchant_id == merchant_id)

    term = q.strip()
    if term:
        pattern = f"%{term}%"
        query = query.where(
            or_(
                Product.name.ilike(pattern),
                Product.brand.ilike(pattern),
                Product.category.ilike(pattern),
                Product.bn.ilike(pattern),
            )
        )
    if category and category != "All":
        query = query.where(Product.category == category)
    if status != "all":
        query = query.where(Product.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = max(1, (total + per - 1) // per)
    page = min(page, pages)

    if sort == "default":
        order = (Product.id.desc(),)
    else:
        col = SORT_COLUMNS[sort]
        primary = col.asc() if direction == "asc" else col.desc()
        order = (primary, Product.id.desc())

    items = db.scalars(query.order_by(*order).offset((page - 1) * per).limit(per)).all()
    categories = db.scalars(
        select(Product.category)
        .where(Product.merchant_id == merchant_id, Product.category != "")
        .distinct()
        .order_by(Product.category)
    ).all()
    brands = db.scalars(
        select(Product.brand)
        .where(Product.merchant_id == merchant_id, Product.brand != "")
        .distinct()
        .order_by(Product.brand)
    ).all()

    return ProductList(
        items=items,
        total=total,
        page=page,
        per=per,
        pages=pages,
        categories=list(categories),
        brands=list(brands),
    )


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    return _get_or_404(db, product_id, merchant_id)


@router.post("", response_model=ProductOut, status_code=201)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    data = payload.model_dump()
    data["slug"] = _unique_slug(db, merchant_id, data["slug"])
    product = Product(merchant_id=merchant_id, **data)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductCreate,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    product = _get_or_404(db, product_id, merchant_id)
    data = payload.model_dump()
    if data["slug"] != product.slug:
        data["slug"] = _unique_slug(db, merchant_id, data["slug"], exclude_id=product_id)
    for key, value in data.items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    product = _get_or_404(db, product_id, merchant_id)
    db.delete(product)
    db.commit()
    return Response(status_code=204)


@router.patch("/{product_id}/status", response_model=ProductOut)
def set_product_status(
    product_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    product = _get_or_404(db, product_id, merchant_id)
    product.status = payload.status
    db.commit()
    db.refresh(product)
    return product


@router.post("/bulk", response_model=BulkResult)
def bulk_products(
    payload: BulkAction,
    db: Session = Depends(get_db),
    merchant_id: int = Depends(get_merchant_id),
):
    if payload.action == "delete":
        result = db.execute(
            delete(Product).where(
                Product.merchant_id == merchant_id, Product.id.in_(payload.ids)
            )
        )
    else:
        new_status = "published" if payload.action == "publish" else "draft"
        result = db.execute(
            update(Product)
            .where(Product.merchant_id == merchant_id, Product.id.in_(payload.ids))
            .values(status=new_status, updated_at=func.now())
        )
    db.commit()
    return BulkResult(affected=result.rowcount or 0)
