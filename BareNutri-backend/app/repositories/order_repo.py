from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import asc, desc, func, select, and_
from sqlalchemy.orm import selectinload
from typing import Optional, List, Tuple
from uuid import UUID
from decimal import Decimal
from datetime import datetime

from app.models.order import Order, OrderItem, OrderTracking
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

    async def list_user_orders(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        limit: int = 20,
        status: Optional[str] = None,
        payment_status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[List[Order], int]:
        query = select(Order).where(Order.user_id == user_id).options(selectinload(Order.items))
        count_query = select(func.count(Order.id)).where(Order.user_id == user_id)

        filters = []
        if status:
            filters.append(Order.status == status)
        if payment_status:
            filters.append(Order.payment_status == payment_status)
        if date_from:
            filters.append(Order.created_at >= date_from)
        if date_to:
            filters.append(Order.created_at <= date_to)

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        sort_columns = {
            "created_at": Order.created_at,
            "total_amount": Order.total_amount,
            "status": Order.status,
        }
        sort_column = sort_columns.get(sort_by, Order.created_at)
        query = query.order_by(desc(sort_column) if sort_order == "desc" else asc(sort_column))
        query = query.offset((page - 1) * limit).limit(limit)

        total = await self.db.scalar(count_query)
        result = await self.db.execute(query)
        return result.scalars().all(), total or 0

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

    async def get_all_orders(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        payment_status: Optional[str] = None,
        user_id: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[Order], int]:
        """Get all orders with optional filters (admin view)"""
        filters = []
        
        if status:
            filters.append(Order.status == status)
        if payment_status:
            filters.append(Order.payment_status == payment_status)
        if user_id:
            filters.append(Order.user_id == user_id)
        if date_from:
            filters.append(Order.created_at >= date_from)
        if date_to:
            filters.append(Order.created_at <= date_to)
        
        # Count query
        count_stmt = select(func.count(Order.id))
        if filters:
            count_stmt = count_stmt.where(and_(*filters))
        total = await self.db.scalar(count_stmt) or 0
        
        # Data query
        stmt = select(Order).options(selectinload(Order.items), selectinload(Order.user))
        if filters:
            stmt = stmt.where(and_(*filters))
        
        # Sorting
        sort_columns = {
            "created_at": Order.created_at,
            "total_amount": Order.total_amount,
            "status": Order.status,
            "order_number": Order.order_number,
        }
        sort_column = sort_columns.get(sort_by, Order.created_at)
        stmt = stmt.order_by(desc(sort_column) if sort_order == "desc" else asc(sort_column))
        
        stmt = stmt.offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return result.scalars().all(), total

    async def get_order_tracking_history(self, order_id: UUID) -> List[OrderTracking]:
        """Get tracking history for an order"""
        stmt = (
            select(OrderTracking)
            .where(OrderTracking.order_id == order_id)
            .order_by(OrderTracking.timestamp.asc())
            .options(selectinload(OrderTracking.changed_by_user))
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def add_tracking_entry(
        self,
        order_id: UUID,
        status: str,
        changed_by_user_id: Optional[UUID] = None,
        notes: Optional[str] = None,
    ) -> OrderTracking:
        """Add a tracking entry when order status changes"""
        tracking = OrderTracking(
            order_id=order_id,
            status=status,
            changed_by_user_id=changed_by_user_id,
            notes=notes,
        )
        self.db.add(tracking)
        await self.db.flush()
        return tracking
