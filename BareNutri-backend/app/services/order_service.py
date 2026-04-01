import uuid
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.order_repo import OrderRepository
from app.repositories.product_repo import ProductRepository
from app.schemas.order import OrderCreate
from app.events.producer import EventProducer
from app.events.topics import KafkaTopics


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

    async def get_user_orders(self, user_id):
        return await self.order_repo.get_user_orders(user_id)

    async def get_order(self, order_id, user_id):
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if str(order.user_id) != str(user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        return order
