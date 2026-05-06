from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from app.cache.redis_client import get_redis
from app.repositories.product_repo import ProductRepository
from app.repositories.order_repo import OrderRepository
from app.models.order import Order, OrderItem
from app.schemas.cart import CartItemInput, CartResponse, CartItemResponse, CheckoutRequest
from app.config import settings
from app.utils.logger import logger


class CartService:
    """
    Redis-based cart service using HASH structure:
    Key format: cart:{userId}
    Field: productId, Value: quantity
    TTL: 24 hours
    """

    CART_TTL = 24 * 60 * 60  # 24 hours
    CART_KEY_PREFIX = "cart:"

    def __init__(self, db: AsyncSession):
        self.db = db
        self.product_repo = ProductRepository(db)
        self.order_repo = OrderRepository(db)

    @staticmethod
    def _get_cart_key(user_id: str) -> str:
        """Generate Redis cart key for user"""
        return f"{CartService.CART_KEY_PREFIX}{user_id}"

    async def _get_redis(self) -> Optional[aioredis.Redis]:
        """Get Redis connection"""
        redis = await get_redis()
        if not redis:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cart service unavailable. Redis not connected.",
            )
        return redis

    # ── Add to Cart ────────────────────────────────────────────────────────

    async def add_to_cart(self, user_id: UUID, data: CartItemInput) -> CartResponse:
        """
        Add item to cart using HINCRBY
        Creates cart key if doesn't exist
        Sets TTL to 24 hours
        """
        redis = await self._get_redis()
        if not redis:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cart service unavailable. Redis is not running. Start Redis: docker run -d -p 6379:6379 redis",
            )
        
        cart_key = self._get_cart_key(str(user_id))
        product_id = str(data.product_id)

        # Verify product exists
        try:
            product = await self.product_repo.get_by_id(data.product_id)
            if not product:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product {data.product_id} not found. Please check the product ID.",
                )
        except Exception as e:
            logger.error(f"Error fetching product: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error while fetching product: {str(e)}",
            )

        try:
            # Use HINCRBY to increment quantity
            result = await redis.hincrby(cart_key, product_id, data.quantity)
            logger.info(f"HINCRBY result: {result}, new quantity in Redis: {result}")

            # Set TTL on cart key (24 hours)
            await redis.expire(cart_key, self.CART_TTL)

            logger.info(f"Added {data.quantity} of product {product_id} to cart for user {user_id}")

            # Return updated cart
            return await self.get_cart(user_id)

        except Exception as e:
            logger.error(f"Error adding to cart (Redis operation): {str(e)}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to add item to cart: {str(e)}",
            )

    # ── Get Cart ───────────────────────────────────────────────────────────

    async def get_cart(self, user_id: UUID) -> CartResponse:
        """
        Get cart items using HGETALL
        Fetches product details from database
        Calculates totals
        """
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))

        try:
            # Use HGETALL to fetch all items
            cart_data = await redis.hgetall(cart_key)

            if not cart_data:
                return CartResponse(user_id=str(user_id), items=[], total_items=0, total_amount=Decimal("0.00"))

            items = []
            total_amount = Decimal("0.00")
            total_items = 0

            for product_id, quantity_str in cart_data.items():
                try:
                    quantity = int(quantity_str)

                    # Fetch product details
                    product = await self.product_repo.get_by_id(UUID(product_id))
                    if not product:
                        logger.warning(f"Product {product_id} not found in database")
                        continue

                    price = Decimal(str(product.price))
                    discount_price = Decimal(str(product.discount_price)) if product.discount_price else None
                    item_price = discount_price if discount_price else price
                    item_subtotal = item_price * quantity

                    # Get image URL safely
                    image_url = None
                    if hasattr(product, 'images') and product.images:
                        image_url = product.images[0] if isinstance(product.images, list) else product.images
                    elif hasattr(product, 'image_url'):
                        image_url = product.image_url

                    item = CartItemResponse(
                        product_id=UUID(product_id),
                        name=product.name,
                        price=price,
                        discount_price=discount_price,
                        quantity=quantity,
                        subtotal=item_subtotal,
                        image_url=image_url,
                    )

                    items.append(item)
                    total_amount += item_subtotal
                    total_items += quantity

                except Exception as item_error:
                    logger.error(f"Error processing cart item {product_id}: {str(item_error)}")
                    continue

            logger.info(f"Retrieved cart for user {user_id}: {len(items)} items, total: {total_amount}")

            return CartResponse(
                user_id=str(user_id),
                items=items,
                total_items=total_items,
                total_amount=total_amount,
            )

        except Exception as e:
            logger.error(f"Error getting cart: {str(e)}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve cart",
            )

    # ── Remove Item ────────────────────────────────────────────────────────

    async def remove_item(self, user_id: UUID, product_id: UUID) -> CartResponse:
        """
        Remove item from cart using HDEL
        """
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))
        product_id_str = str(product_id)

        try:
            # Use HDEL to remove item
            removed = await redis.hdel(cart_key, product_id_str)

            if removed:
                logger.info(f"Removed product {product_id} from cart for user {user_id}")
            else:
                logger.warning(f"Product {product_id} not found in cart for user {user_id}")

            # Return updated cart
            return await self.get_cart(user_id)

        except Exception as e:
            logger.error(f"Error removing item from cart: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to remove item from cart",
            )

    # ── Clear Cart ─────────────────────────────────────────────────────────

    async def clear_cart(self, user_id: UUID) -> dict:
        """
        Clear entire cart using DEL
        """
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))

        try:
            # Use DEL to remove entire hash
            deleted = await redis.delete(cart_key)

            logger.info(f"Cleared cart for user {user_id}")

            return {
                "message": "Cart cleared successfully",
                "user_id": str(user_id),
            }

        except Exception as e:
            logger.error(f"Error clearing cart: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to clear cart",
            )

    # ── Checkout ───────────────────────────────────────────────────────────

    async def checkout(self, user_id: UUID, data: CheckoutRequest) -> dict:
        """
        Checkout process:
        1. Fetch cart from Redis
        2. Convert hash to list of objects
        3. Save order in PostgreSQL
        4. Clear Redis cart
        Uses async transaction
        """
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))

        try:
            # Fetch cart from Redis
            cart_data = await redis.hgetall(cart_key)

            if not cart_data:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cart is empty. Add items before checkout.",
                )

            # Convert cart to order items
            order_items_data = []
            subtotal = Decimal("0.00")

            for product_id, quantity_str in cart_data.items():
                quantity = int(quantity_str)

                # Fetch product
                product = await self.product_repo.get_by_id(UUID(product_id))
                if not product:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Product {product_id} not found",
                    )

                # Use discount price if available
                unit_price = product.discount_price if product.discount_price else product.price
                total_price = Decimal(str(unit_price)) * quantity

                order_items_data.append({
                    "product_id": UUID(product_id),
                    "product": product,
                    "quantity": quantity,
                    "unit_price": Decimal(str(unit_price)),
                    "total_price": total_price,
                })

                subtotal += total_price

            # Create order in PostgreSQL using async transaction
            order = await self.order_repo.create_order(
                user_id=user_id,
                items_data=order_items_data,
                subtotal=subtotal,
                total_amount=subtotal,
                shipping_address=data.shipping_address,
                payment_method=data.payment_method,
                notes=data.notes,
            )

            # Clear Redis cart after successful save
            await redis.delete(cart_key)

            logger.info(f"Checkout successful. Order {order.order_number} created for user {user_id}")

            return {
                "message": "Checkout successful",
                "order_id": str(order.id),
                "order_number": order.order_number,
                "total_amount": str(order.total_amount),
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Checkout error: {str(e)}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Checkout failed. Please try again.",
            )

    # ── Get Cart Count ─────────────────────────────────────────────────────

    async def get_cart_count(self, user_id: UUID) -> int:
        """Get total items in cart"""
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))

        try:
            count = await redis.hlen(cart_key)
            return count
        except Exception as e:
            logger.error(f"Error getting cart count: {str(e)}")
            return 0

    # ── Update Quantity ────────────────────────────────────────────────────

    async def update_quantity(self, user_id: UUID, product_id: UUID, quantity: int) -> CartResponse:
        """Update quantity of item in cart using HSET"""
        redis = await self._get_redis()
        cart_key = self._get_cart_key(str(user_id))
        product_id_str = str(product_id)

        if quantity <= 0:
            return await self.remove_item(user_id, product_id)

        try:
            # Verify product exists
            product = await self.product_repo.get_by_id(product_id)
            if not product:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Product not found",
                )

            # Use HSET to update quantity
            await redis.hset(cart_key, product_id_str, quantity)
            await redis.expire(cart_key, self.CART_TTL)

            logger.info(f"Updated quantity for product {product_id} to {quantity}")

            return await self.get_cart(user_id)

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error updating quantity: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update quantity",
            )
