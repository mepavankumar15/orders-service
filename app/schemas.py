from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class SellerCreate(BaseModel):
    name: str
    email: str


class SellerOut(BaseModel):
    id: int
    name: str
    email: str

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    name: str
    price: float
    stock: int
    seller_id: int


class ProductOut(BaseModel):
    id: int
    name: str
    price: float
    stock: int
    seller_id: int

    class Config:
        from_attributes = True


class OrderCreate(BaseModel):
    product_id: int
    quantity: int
    idempotency_key: Optional[str] = None


class OrderOut(BaseModel):
    id: int
    product_id: int
    quantity: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
