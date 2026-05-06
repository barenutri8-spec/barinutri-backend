from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import Optional, List
from uuid import UUID
from decimal import Decimal

from app.models.order import Order, OrderItem
from app.core.constants import OrderStatus, PaymentStatus
from app.utils.logger import logger
import uuid


class OrderRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, order_id: UUID) -> Optional[Order]:
        result = await self.db.execute(
            select(Order).where(Order.id == order_id).options(selectinload(Order.items))
        )
        return result.scalar_one_or_none()

    async def get_by_order_number(self, order_number: str) -> Optional[Order]:
        result = await self.db.execute(select(Order).where(Order.order_number == order_number))
        return result.scalar_one_or_none()

    async def get_user_orders(self, user_id: UUID, skip: int = 0, limit: int = 20) -> List[Order]:
        result = await self.db.execute(
            select(Order)
            .where(Order.user_id == user_id)
            .options(selectinload(Order.items))
            .offset(skip)
            .limit(limit)
            .order_by(Order.created_at.desc())
        )
        return result.scalars().all()

    async def create(self, **kwargs) -> Order:
        order = Order(**kwargs)
        self.db.add(order)
        await self.db.flush()
        return order

    async def create_order(
        self,
        user_id: UUID,
        items_data: List[dict],
        subtotal: Decimal,
        total_amount: Decimal,
        shipping_address: dict,
        payment_method: str,
        notes: Optional[str] = None,
    ) -> Order:
        """
        Create order with items in async transaction
        
        Args:
            user_id: User creating order
            items_data: List of dicts with product_id, quantity, unit_price, total_price
            subtotal: Order subtotal
            total_amount: Final total
            shipping_address: Shipping address dict
            payment_method: Payment method
            notes: Optional notes
        
        Returns:
            Created Order object
        """
        try:
            # Generate unique order number
            order_number = f"ORD-{uuid.uuid4().hex[:10].upper()}"
            
            # Create order
            order = Order(
                user_id=user_id,
                order_number=order_number,
                status=OrderStatus.PENDING,
                payment_status=PaymentStatus.PENDING,
                subtotal=subtotal,
                discount_amount=Decimal("0"),
                shipping_amount=Decimal("0"),
                total_amount=total_amount,
                shipping_address=shipping_address,
                payment_method=payment_method,
                notes=notes,
            )
            
            self.db.add(order)
            await self.db.flush()  # Get order ID
            
            # Add order items
            for item_data in items_data:
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=item_data["product_id"],
                    quantity=item_data["quantity"],
                    unit_price=item_data["unit_price"],
                    total_price=item_data["total_price"],
                )
                self.db.add(order_item)
            
            # Commit transaction
            await self.db.flush()
            await self.db.refresh(order, ["items"])
            
            logger.info(f"Order {order_number} created successfully for user {user_id}")
            return order
            
        except Exception as e:
            logger.error(f"Error creating order: {str(e)}", exc_info=True)
            await self.db.rollback()
            raise

    async def add_item(self, **kwargs) -> OrderItem:
        item = OrderItem(**kwargs)
        self.db.add(item)
        await self.db.flush()
        return item

    async def update_status(self, order: Order, status: str) -> Order:
        order.status = status
        await self.db.flush()
        await self.db.refresh(order)
        return order
