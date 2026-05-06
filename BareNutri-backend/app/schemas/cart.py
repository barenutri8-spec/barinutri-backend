from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from decimal import Decimal


# ── Requests ──────────────────────────────────────────────────────────────

class CartItemInput(BaseModel):
    """Add or update cart item"""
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


class CartItem(BaseModel):
    """Cart item reference"""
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


class CartItemRemove(BaseModel):
    """Remove item from cart"""
    product_id: UUID

    model_config = {
        "json_schema_extra": {
            "example": {
                "product_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
            }
        }
    }


class CheckoutRequest(BaseModel):
    """Checkout request with shipping and payment info"""
    shipping_address: str = Field(..., min_length=10)
    payment_method: str = Field(..., pattern="^(card|upi|netbanking|wallet)$")
    notes: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "shipping_address": "123 Main Street, New York, NY 10001, USA",
                "payment_method": "card",
                "notes": "Please deliver before 6 PM"
            }
        }
    }


# ── Responses ─────────────────────────────────────────────────────────────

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
