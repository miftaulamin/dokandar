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
