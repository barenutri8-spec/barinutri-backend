from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.session import get_db
from app.services.cart_service import CartService
from app.schemas.cart import CartItemInput, CartResponse, CartItemRemove, CheckoutRequest
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/cart", tags=["Cart"])


# ── Add to Cart ───────────────────────────────────────────────────────────

@router.post(
    "/add",
    response_model=CartResponse,
    summary="Add item to cart",
    description="Add a product to user's cart with quantity. Uses Redis HINCRBY for scalability.",
)
async def add_to_cart(
    data: CartItemInput,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Add product to cart:
    - Creates/updates cart in Redis using HINCRBY
    - Sets 24-hour TTL on cart key
    - Returns updated cart with product details and totals
    
    **Redis Structure**: 
    - Key: `cart:{userId}`
    - Field: `productId`, Value: `quantity`
    """
    service = CartService(db)
    return await service.add_to_cart(current_user.id, data)


# ── Get My Cart ───────────────────────────────────────────────────────────

@router.get(
    "/my-cart",
    response_model=CartResponse,
    summary="Get my cart",
    description="Get current user's cart. Fetches all items with product details and totals.",
)
async def get_my_cart(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get cart contents:
    - Fetches cart hash from Redis using HGETALL
    - Enriches with product details from database
    - Calculates subtotal and item count
    - Returns empty cart if no items exist
    """
    service = CartService(db)
    return await service.get_cart(current_user.id)


# ── Get Cart Count (MUST BE BEFORE /{user_id}) ────────────────────────────

@router.get(
    "/count",
    summary="Get cart item count",
    description="Get number of unique items in cart. Uses HLEN from Redis.",
)
async def get_cart_count(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get cart item count:
    - Uses HLEN to get number of fields in hash
    - Fast operation for UI badge updates
    """
    service = CartService(db)
    count = await service.get_cart_count(current_user.id)
    return {"count": count, "user_id": str(current_user.id)}


# ── Get Cart by User ID ───────────────────────────────────────────────────

@router.get(
    "/{user_id}",
    response_model=CartResponse,
    summary="Get user's cart",
    description="Fetch cart items for a specific user. Uses HGETALL from Redis.",
)
async def get_cart(
    user_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get cart for specified user (admin endpoint)"""
    service = CartService(db)
    return await service.get_cart(user_id)


# ── Remove Item ───────────────────────────────────────────────────────────

@router.delete(
    "/items/{product_id}",
    response_model=CartResponse,
    summary="Remove item from cart",
    description="Remove a product from user's cart. Uses Redis HDEL operation.",
)
async def remove_item(
    product_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Remove item from cart:
    - Removes field from Redis hash using HDEL
    - Returns updated cart
    """
    service = CartService(db)
    return await service.remove_item(current_user.id, product_id)


# ── Alternative Remove Endpoint ────────────────────────────────────────────

@router.delete(
    "/remove",
    response_model=CartResponse,
    summary="Remove item from cart (JSON body)",
    description="Remove a product from user's cart using JSON request body.",
)
async def remove_item_json(
    data: CartItemRemove,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove item using JSON request body"""
    service = CartService(db)
    return await service.remove_item(current_user.id, data.product_id)


# ── Clear Cart ────────────────────────────────────────────────────────────

@router.delete(
    "/clear",
    summary="Clear entire cart",
    description="Remove all items from user's cart. Uses Redis DEL operation.",
)
async def clear_cart(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Clear cart:
    - Removes entire cart hash from Redis using DEL
    - Returns confirmation message
    """
    service = CartService(db)
    return await service.clear_cart(current_user.id)


# ── Update Quantity ───────────────────────────────────────────────────────

@router.put(
    "/items/{product_id}",
    response_model=CartResponse,
    summary="Update item quantity",
    description="Update quantity of a product in cart. Uses HSET for direct updates.",
)
async def update_quantity_path(
    product_id: UUID,
    data: CartItemInput,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update item quantity:
    - Uses HSET to set exact quantity
    - If quantity is 0 or negative, removes item
    - Returns updated cart
    """
    service = CartService(db)
    return await service.update_quantity(current_user.id, product_id, data.quantity)


# ── Checkout ──────────────────────────────────────────────────────────────

@router.post(
    "/checkout",
    status_code=status.HTTP_201_CREATED,
    summary="Checkout and create order",
    description="""
Checkout process:
1. Fetch cart from Redis
2. Validate all products exist
3. Calculate totals using discount prices if available
4. Create Order and OrderItems in PostgreSQL (async transaction)
5. Clear Redis cart on success

Returns created order details.
""",
)
async def checkout(
    data: CheckoutRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Checkout:
    - Validates cart contains items
    - Fetches current product prices/discounts
    - Creates atomic order transaction
    - Clears cart from Redis after commit
    - Returns order confirmation with order number and ID
    """
    service = CartService(db)
    return await service.checkout(current_user.id, data)
