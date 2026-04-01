from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.repositories.order_repo import OrderRepository
from app.integrations.razorpay import RazorpayClient
from app.core.constants import PaymentStatus, OrderStatus


class PaymentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.order_repo = OrderRepository(db)
        self.razorpay = RazorpayClient()

    async def create_payment_order(self, order_id, user_id):
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if str(order.user_id) != str(user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

        payment_order = await self.razorpay.create_order(
            amount=int(order.total_amount * 100),  # paise
            currency="INR",
            receipt=order.order_number,
        )
        return payment_order

    async def verify_payment(self, order_id, payment_data: dict, user_id):
        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

        is_valid = self.razorpay.verify_signature(payment_data)
        if not is_valid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment verification failed")

        order.payment_status = PaymentStatus.SUCCESS
        order.payment_id = payment_data.get("razorpay_payment_id")
        order.status = OrderStatus.CONFIRMED
        await self.db.flush()

        return {"message": "Payment verified successfully", "order_id": str(order.id)}
