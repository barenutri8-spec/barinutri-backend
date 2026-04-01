import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings
from app.utils.logger import logger


class EmailClient:
    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_email = settings.EMAIL_FROM

    async def send_email(self, to: str, subject: str, html_body: str) -> bool:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(self.host, self.port) as server:
                server.starttls()
                server.login(self.user, self.password)
                server.sendmail(self.from_email, to, msg.as_string())

            logger.info(f"Email sent to {to}: {subject}")
            return True
        except Exception as e:
            logger.error(f"Email sending failed to {to}: {e}")
            return False

    async def send_otp_email(self, to: str, otp: str) -> bool:
        subject = "Your BareNutri OTP"
        html = f"""
        <html><body>
            <h2>Your OTP is: <strong>{otp}</strong></h2>
            <p>This OTP is valid for {settings.OTP_EXPIRE_MINUTES} minutes.</p>
        </body></html>
        """
        return await self.send_email(to, subject, html)

    async def send_order_confirmation(self, to: str, order_number: str) -> bool:
        subject = f"Order Confirmed - {order_number}"
        html = f"""
        <html><body>
            <h2>Your order <strong>{order_number}</strong> has been confirmed!</h2>
            <p>Thank you for shopping with BareNutri.</p>
        </body></html>
        """
        return await self.send_email(to, subject, html)
