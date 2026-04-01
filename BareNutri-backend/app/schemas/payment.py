from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "razorpay_order_id": "order_OQg3zY5hKFBBBB",
                "razorpay_payment_id": "pay_OQg3zY5hKFAAAA",
                "razorpay_signature": "9ef4dffbfd84f1318f6739a3ce19f9d85851857ae648f114332d8401e57174"
            }
        }
    }


class PaymentWebhookPayload(BaseModel):
    event: str
    payload: dict

    model_config = {
        "json_schema_extra": {
            "example": {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_OQg3zY5hKFAAAA",
                            "order_id": "order_OQg3zY5hKFBBBB",
                            "amount": 29900,
                            "currency": "INR",
                            "status": "captured"
                        }
                    }
                }
            }
        }
    }


class PaymentInitiateResponse(BaseModel):
    razorpay_order_id: str
    amount: int
    currency: str
    receipt: str
    key_id: str
