import uuid
from datetime import datetime
from typing import Optional, Tuple, List
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.order_repo import OrderRepository
from app.repositories.product_repo import ProductRepository
from app.services.audit_service import AuditService
from app.schemas.order import OrderCreate, OrderListResponse
from app.events.producer import EventProducer
from app.events.topics import KafkaTopics
from app.models.order import Order


class OrderService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.order_repo = OrderRepository(db)
        self.product_repo = ProductRepository(db)

    async def create_order(self, user_id, data: OrderCreate):
        subtotal = 0
        items_data = []

        for item in data.items:
            product = await self.product_repo.get_by_id(item.product_id)
            if not product or not product.is_active:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {item.product_id} not found")

            unit_price = product.discount_price or product.price
            total_price = unit_price * item.quantity
            subtotal += total_price
            items_data.append({"product_id": item.product_id, "quantity": item.quantity, "unit_price": unit_price, "total_price": total_price})

        order_number = f"ORD-{uuid.uuid4().hex[:10].upper()}"
        order = await self.order_repo.create(
            user_id=user_id,
            order_number=order_number,
            subtotal=subtotal,
            total_amount=subtotal,
            shipping_address=data.shipping_address,
            payment_method=data.payment_method,
            notes=data.notes,
        )

        for item in items_data:
            await self.order_repo.add_item(order_id=order.id, **item)

        await self.db.refresh(order)

        # Publish event
        producer = EventProducer()
        await producer.publish(KafkaTopics.ORDER_CREATED, {"order_id": str(order.id), "user_id": str(user_id)})

        return order

    async def get_user_orders(
        self,
        user_id,
        *,
        page: int = 1,
        limit: int = 20,
        status: Optional[str] = None,
        payment_status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> OrderListResponse:
        items, total = await self.order_repo.list_user_orders(
            user_id=user_id,
            page=page,
            limit=limit,
            status=status,
            payment_status=payment_status,
            date_from=date_from,
            date_to=date_to,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return OrderListResponse(
            items=items,
            total=total,
            page=page,
            limit=limit,
            pages=(total + limit - 1) // limit,
        )

    async def get_order(self, order_id, user_id):
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if str(order.user_id) != str(user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        return order

    # Admin methods
    async def get_admin_orders(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        payment_status: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[Order], int]:
        """Get all orders (admin view) with filters"""
        orders, total = await self.order_repo.get_all_orders(
            skip=skip,
            limit=limit,
            status=status,
            payment_status=payment_status,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return orders, total

    async def update_order_status(
        self,
        order_id: uuid.UUID,
        new_status: str,
        admin_user_id: uuid.UUID,
        notes: Optional[str] = None,
    ) -> Order:
        """Update order status and log the change"""
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        old_status = order.status
        order.status = new_status
        self.db.add(order)
        await self.db.flush()

        # Add tracking entry
        await self.order_repo.add_tracking_entry(
            order_id=order_id,
            status=new_status,
            changed_by_user_id=admin_user_id,
            notes=notes,
        )

        # Log audit
        audit_service = AuditService(self.db)
        await audit_service.log_order_status_change(
            admin_user_id=admin_user_id,
            order_id=order_id,
            old_status=old_status,
            new_status=new_status,
            notes=notes,
        )

        # Publish event
        producer = EventProducer()
        await producer.publish(
            KafkaTopics.ORDER_CREATED,  # TODO: Create ORDER_STATUS_CHANGED topic
            {
                "order_id": str(order_id),
                "old_status": old_status,
                "new_status": new_status,
                "changed_by": str(admin_user_id),
            },
        )

        return order

    async def get_order_tracking_history(self, order_id: uuid.UUID):
        """Get tracking history for an order"""
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )
        
        tracking_history = await self.order_repo.get_order_tracking_history(order_id)
        return tracking_history
