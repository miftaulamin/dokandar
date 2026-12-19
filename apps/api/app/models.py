from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("status IN ('draft','published')", name="ck_products_status"),
        CheckConstraint("price > 0", name="ck_products_price_positive"),
        CheckConstraint("stock >= 0", name="ck_products_stock_nonnegative"),
        Index("ix_products_merchant_status", "merchant_id", "status"),
        Index("ix_products_merchant_category", "merchant_id", "category"),
        Index(
            "ix_products_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    bn: Mapped[str] = mapped_column(String(200), server_default=text("''"), default="")
    brand: Mapped[str] = mapped_column(String(120), server_default=text("''"), default="")
    category: Mapped[str] = mapped_column(String(80), server_default=text("''"), default="")
    description: Mapped[str] = mapped_column(Text, server_default=text("''"), default="")
    price: Mapped[int] = mapped_column(Integer)
    compare_price: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    stock: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    status: Mapped[str] = mapped_column(String(12), server_default="draft", default="draft")
    emoji: Mapped[str] = mapped_column(String(16), server_default="🛍️", default="🛍️")
    bg: Mapped[str] = mapped_column(String(16), server_default="#f0edff", default="#f0edff")
    img: Mapped[str] = mapped_column(Text, server_default=text("''"), default="")
    photos: Mapped[list] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), default=list
    )
    variants: Mapped[list] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), default=list
    )
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    seo_title: Mapped[str] = mapped_column(String(200), server_default=text("''"), default="")
    seo_desc: Mapped[str] = mapped_column(String(400), server_default=text("''"), default="")
    featured: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
