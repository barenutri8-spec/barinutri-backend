from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.session import get_db
from app.services.payment_service import PaymentService
from app.schemas.payment import PaymentVerifyRequest, PaymentWebhookPayload
from app.core.dependencies import get_current_user

router = APIRouter()


@router.post(
    "/orders/{order_id}/initiate",
    summary="Initiate payment",
    description="""
Create a Razorpay order for payment.

Returns `razorpay_order_id`, `amount` (in paise), and `key_id` to use in Razorpay checkout on the frontend.

**No request body needed** — just pass the `order_id` in the URL.
""",
)
async def initiate_payment(
    order_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = PaymentService(db)
    return await service.create_payment_order(order_id, current_user.id)


@router.post(
    "/orders/{order_id}/verify",
    summary="Verify payment signature",
    description="""
After Razorpay checkout succeeds on the frontend, send the three IDs here to verify the payment.

On success, order status changes to **confirmed** and payment status to **success**.
""",
)
async def verify_payment(
    order_id: UUID,
    payment_data: PaymentVerifyRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = PaymentService(db)
    return await service.verify_payment(order_id, payment_data.model_dump(), current_user.id)


@router.post(
    "/webhook",
    summary="Razorpay webhook",
    description="""
Razorpay sends event notifications to this endpoint.

Configure this URL in your Razorpay Dashboard → Settings → Webhooks:
`https://yourdomain.com/api/v1/payments/webhook`

**Supported events:** `payment.captured`, `payment.failed`, `refund.created`
""",
)
async def payment_webhook(payload: PaymentWebhookPayload):
    # TODO: verify X-Razorpay-Signature header
    return {"status": "received", "event": payload.event}
