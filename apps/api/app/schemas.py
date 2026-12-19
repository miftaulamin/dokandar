import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ProductStatus = Literal["draft", "published"]


def slugify(value: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return s or "product"


class Variant(BaseModel):
    name: str = Field(default="", max_length=120)
    price: int = Field(default=0, ge=0)
    stock: int = Field(default=0, ge=0)
    img: str = ""


class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    bn: str = Field(default="", max_length=200)
    brand: str = Field(default="", max_length=120)
    category: str = Field(default="", max_length=80)
    description: str = ""
    price: int = Field(ge=1, le=100_000_000)
    compare_price: int = Field(default=0, ge=0, le=100_000_000)
    stock: int = Field(default=0, ge=0, le=10_000_000)
    status: ProductStatus = "draft"
    emoji: str = Field(default="🛍️", max_length=16)
    bg: str = Field(default="#f0edff", max_length=16)
    img: str = ""
    photos: list[str] = Field(default_factory=list)
    variants: list[Variant] = Field(default_factory=list)
    slug: str = Field(default="", max_length=200)
    seo_title: str = Field(default="", max_length=200)
    seo_desc: str = Field(default="", max_length=400)
    featured: bool = False

    @field_validator(
        "name", "bn", "brand", "category", "description", "seo_title", "seo_desc", "slug",
        mode="before",
    )
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        if not v:
            raise ValueError("Product name is required")
        return v

    @model_validator(mode="after")
    def _rules(self):
        if self.compare_price and self.compare_price <= self.price:
            self.compare_price = 0
        if not self.slug:
            self.slug = slugify(self.name)
        return self


class ProductCreate(ProductBase):
    pass


class ProductOut(ProductBase):
    id: int
    merchant_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductList(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    per: int
    pages: int
    categories: list[str]
    brands: list[str] = Field(default_factory=list)


class StatusUpdate(BaseModel):
    status: ProductStatus


class BulkAction(BaseModel):
    action: Literal["publish", "draft", "delete"]
    ids: list[int] = Field(min_length=1, max_length=1000)


class BulkResult(BaseModel):
    affected: int


class UploadResult(BaseModel):
    url: str
    bytes: int


# ===== Orders =====

OrderStatus = Literal["pending", "confirmed", "shipped", "delivered", "cancelled", "returned"]


class OrderItemOut(BaseModel):
    id: int
    product_id: int | None
    name: str
    variant: str
    image: str
    price: int
    qty: int

    model_config = ConfigDict(from_attributes=True)


class OrderEvent(BaseModel):
    label: str
    at: datetime


class OrderOut(BaseModel):
    id: int
    merchant_id: int
    order_no: str
    customer_name: str
    customer_phone: str
    customer_address: str
    city: str
    note: str
    status: OrderStatus
    payment_method: str
    subtotal: int
    delivery_fee: int
    discount: int
    total: int
    paid_amount: int = 0
    merchant_note: str = ""
    events: list[OrderEvent] = Field(default_factory=list)
    items: list[OrderItemOut]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrderCounts(BaseModel):
    all: int = 0
    pending: int = 0
    confirmed: int = 0
    shipped: int = 0
    delivered: int = 0
    cancelled: int = 0
    returned: int = 0


class OrderSummary(BaseModel):
    needs_action: int = 0
    to_ship: int = 0
    in_courier: int = 0
    delivered: int = 0
    revenue: int = 0
    cancelled_returned: int = 0


class OrderList(BaseModel):
    items: list[OrderOut]
    total: int
    page: int
    per: int
    pages: int
    counts: OrderCounts
    summary: OrderSummary


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderPaymentIn(BaseModel):
    amount: int = Field(ge=1, le=100_000_000)
    note: str = Field(default="", max_length=200)

    @field_validator("note", mode="before")
    @classmethod
    def _strip_note(cls, v):
        return v.strip() if isinstance(v, str) else v


class OrderDeliveryIn(BaseModel):
    customer_name: str = Field(min_length=1, max_length=120)
    customer_phone: str = Field(min_length=3, max_length=20)
    customer_address: str = Field(default="", max_length=1000)
    city: str = Field(default="", max_length=60)
    delivery_fee: int = Field(default=0, ge=0, le=100_000)

    @field_validator("customer_name", "customer_phone", "customer_address", "city", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("customer_name")
    @classmethod
    def _name_required(cls, v: str) -> str:
        if not v:
            raise ValueError("Recipient name is required")
        return v


class OrderNoteIn(BaseModel):
    merchant_note: str = Field(default="", max_length=1000)


class OrderItemUpdateIn(BaseModel):
    price: int = Field(ge=1, le=100_000_000)
    qty: int = Field(ge=1, le=10_000)


class OrderItemAddIn(BaseModel):
    product_id: int
    qty: int = Field(default=1, ge=1, le=10_000)


# ===== Stock =====


class StockCounts(BaseModel):
    all: int = 0
    in_stock: int = 0
    low: int = 0
    out: int = 0


class StockSummary(BaseModel):
    products: int = 0
    units: int = 0
    low: int = 0
    out: int = 0
    value: int = 0
    low_threshold: int = 3


class StockList(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    per: int
    pages: int
    counts: StockCounts
    summary: StockSummary
    categories: list[str]


class StockUpdateIn(BaseModel):
    stock: int = Field(ge=0, le=10_000_000)
    note: str = Field(default="", max_length=240)

    @field_validator("note", mode="before")
    @classmethod
    def _strip_note(cls, v):
        return v.strip() if isinstance(v, str) else v


class StockMovementOut(BaseModel):
    id: int
    product_id: int | None
    product_name: str
    delta: int
    stock_before: int
    stock_after: int
    note: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StockUpdateOut(BaseModel):
    product: ProductOut
    movement: StockMovementOut | None = None


class StockMovementList(BaseModel):
    items: list[StockMovementOut]
    total: int
    page: int
    per: int
    pages: int
