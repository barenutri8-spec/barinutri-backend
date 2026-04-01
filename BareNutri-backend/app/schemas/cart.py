from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from decimal import Decimal


class CartItemAdd(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0, le=100)

    model_config = {
        "json_schema_extra": {
            "example": {
                "product_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "quantity": 2
            }
        }
    }


class CartItemResponse(BaseModel):
    product_id: UUID
    name: str
    price: Decimal
    discount_price: Optional[Decimal] = None
    quantity: int
    subtotal: Decimal
    image_url: Optional[str] = None


class CartResponse(BaseModel):
    user_id: str
    items: List[CartItemResponse] = []
    total_items: int = 0
    total_amount: Decimal = Decimal("0.00")
