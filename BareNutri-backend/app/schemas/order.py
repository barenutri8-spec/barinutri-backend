from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID
from decimal import Decimal
from datetime import datetime


class OrderItemCreate(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class OrderCreate(BaseModel):
    items: List[OrderItemCreate] = Field(..., min_length=1)
    shipping_address: Dict[str, Any]
    payment_method: Optional[str] = None
    notes: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "items": [
                    {"product_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6", "quantity": 2},
                    {"product_id": "7b4e9f12-3c8d-4a1e-9f6b-1d2e3c4b5a6f", "quantity": 1}
                ],
                "shipping_address": {
                    "full_name": "John Doe",
                    "phone": "+919876543210",
                    "line1": "42, MG Road",
                    "line2": "Near Central Mall",
                    "city": "Bangalore",
                    "state": "Karnataka",
                    "pincode": "560001",
                    "country": "India"
                },
                "payment_method": "razorpay",
                "notes": "Please deliver before 6 PM"
            }
        }
    }


class OrderItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    quantity: int
    unit_price: Decimal
    total_price: Decimal

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    id: UUID
    order_number: str
    status: str
    payment_status: str
    subtotal: Decimal
    discount_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_address: Optional[Dict[str, Any]]
    payment_method: Optional[str]
    items: List[OrderItemResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderListResponse(BaseModel):
    items: List[OrderResponse]
    total: int
    page: int
    limit: int
    pages: int


class OrderStatusUpdate(BaseModel):
    status: str

    model_config = {
        "json_schema_extra": {
            "example": {"status": "shipped"}
        }
    }
