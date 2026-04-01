from fastapi import APIRouter, Depends
from uuid import UUID
from decimal import Decimal

from app.core.dependencies import get_current_user
from app.schemas.cart import CartItemAdd, CartResponse

router = APIRouter()


@router.get(
    "/",
    response_model=CartResponse,
    summary="Get my cart",
    description="Returns all items in the current user's cart.",
)
async def get_cart(current_user=Depends(get_current_user)):
    return CartResponse(
        user_id=str(current_user.id),
        items=[],
        total_items=0,
        total_amount=Decimal("0.00"),
    )


@router.post(
    "/items",
    summary="Add item to cart",
    description="Add a product to the cart or increase quantity if already added.",
)
async def add_to_cart(item: CartItemAdd, current_user=Depends(get_current_user)):
    return {
        "message": "Item added to cart",
        "product_id": str(item.product_id),
        "quantity": item.quantity,
    }


@router.put(
    "/items/{product_id}",
    summary="Update item quantity",
    description="Update the quantity of an existing cart item.",
)
async def update_cart_item(
    product_id: UUID,
    item: CartItemAdd,
    current_user=Depends(get_current_user),
):
    return {
        "message": "Cart item updated",
        "product_id": str(product_id),
        "quantity": item.quantity,
    }


@router.delete(
    "/items/{product_id}",
    summary="Remove item from cart",
    description="Remove a specific product from the cart.",
)
async def remove_from_cart(product_id: UUID, current_user=Depends(get_current_user)):
    return {"message": "Item removed from cart", "product_id": str(product_id)}


@router.delete(
    "/",
    summary="Clear cart",
    description="Remove all items from the cart.",
)
async def clear_cart(current_user=Depends(get_current_user)):
    return {"message": "Cart cleared"}
