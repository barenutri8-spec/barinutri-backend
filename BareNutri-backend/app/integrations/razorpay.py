import hmac
import hashlib
from app.config import settings
from app.utils.logger import logger


class RazorpayClient:
    def __init__(self):
        self.key_id = settings.RAZORPAY_KEY_ID
        self.key_secret = settings.RAZORPAY_KEY_SECRET

    async def create_order(self, amount: int, currency: str = "INR", receipt: str = "") -> dict:
        try:
            import razorpay
            client = razorpay.Client(auth=(self.key_id, self.key_secret))
            order = client.order.create({
                "amount": amount,
                "currency": currency,
                "receipt": receipt,
                "payment_capture": 1,
            })
            return order
        except Exception as e:
            logger.error(f"Razorpay order creation failed: {e}")
            raise

    def verify_signature(self, payment_data: dict) -> bool:
        try:
            razorpay_order_id = payment_data.get("razorpay_order_id", "")
            razorpay_payment_id = payment_data.get("razorpay_payment_id", "")
            razorpay_signature = payment_data.get("razorpay_signature", "")

            message = f"{razorpay_order_id}|{razorpay_payment_id}"
            expected = hmac.new(
                self.key_secret.encode("utf-8"),
                message.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, razorpay_signature)
        except Exception as e:
            logger.error(f"Razorpay signature verification failed: {e}")
            return False
