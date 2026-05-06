import smtplib
import asyncio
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

    def _send_smtp(self, to: str, subject: str, html_body: str) -> bool:
        """Synchronous SMTP operation (runs in thread pool)"""
        try:
            logger.info(f"Attempting to send email to {to} via {self.host}:{self.port}")
            
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(self.host, self.port) as server:
                logger.info("SMTP connection established")
                server.starttls()
                logger.info("STARTTLS enabled")
                server.login(self.user, self.password)
                logger.info(f"Login successful for {self.user}")
                server.sendmail(self.from_email, to, msg.as_string())
                logger.info(f"Email sent to {to}: {subject}")

            return True
        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP Authentication failed: {str(e)}")
            logger.error("Check SMTP_USER and SMTP_PASSWORD in .env")
            return False
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Email sending failed to {to}: {str(e)}", exc_info=True)
            return False

    async def send_email(self, to: str, subject: str, html_body: str) -> bool:
        """Async wrapper for SMTP operation"""
        return await asyncio.to_thread(self._send_smtp, to, subject, html_body)

    async def send_otp_email(self, to: str, otp: str) -> bool:
        subject = "Your BareNutri OTP"
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <style>
                * {{ margin: 0; padding: 0; box-sizing: border-box; }}
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f4f4; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .email-wrapper {{
                    background-color: #ffffff;
                    border-radius: 8px;
                    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
                    overflow: hidden;
                }}
                .header {{
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 40px 20px;
                    text-align: center;
                }}
                .header h1 {{ font-size: 28px; margin-bottom: 10px; }}
                .header p {{ font-size: 14px; opacity: 0.9; }}
                .content {{
                    padding: 40px 30px;
                    text-align: center;
                }}
                .otp-section {{
                    margin: 30px 0;
                    padding: 30px;
                    background-color: #f8f9fa;
                    border-radius: 8px;
                    border-left: 4px solid #667eea;
                }}
                .otp-label {{
                    font-size: 14px;
                    color: #666;
                    margin-bottom: 15px;
                    text-transform: uppercase;
                    letter-spacing: 1px;
                }}
                .otp-code {{
                    font-size: 48px;
                    font-weight: bold;
                    color: #667eea;
                    letter-spacing: 8px;
                    font-family: 'Courier New', monospace;
                    margin: 20px 0;
                    padding: 20px;
                    background-color: white;
                    border-radius: 4px;
                    border: 2px dashed #667eea;
                }}
                .expiry {{
                    background-color: #fff3cd;
                    border: 1px solid #ffc107;
                    color: #856404;
                    padding: 15px;
                    border-radius: 4px;
                    margin: 20px 0;
                    font-size: 14px;
                }}
                .footer {{
                    padding: 20px 30px;
                    background-color: #f8f9fa;
                    border-top: 1px solid #e9ecef;
                    text-align: center;
                    font-size: 12px;
                    color: #999;
                }}
                .footer p {{ margin: 5px 0; }}
                .warning {{
                    color: #dc3545;
                    font-size: 13px;
                    margin-top: 20px;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="email-wrapper">
                    <div class="header">
                        <h1>BareNutri</h1>
                        <p>Secure Login Verification</p>
                    </div>
                    
                    <div class="content">
                        <p style="font-size: 16px; color: #333; margin-bottom: 20px;">
                            Hello,
                        </p>
                        <p style="font-size: 15px; color: #666; margin-bottom: 30px;">
                            We've received a request to access your BareNutri account. Use the OTP code below to complete your login:
                        </p>
                        
                        <div class="otp-section">
                            <div class="otp-label">Your One-Time Password</div>
                            <div class="otp-code">{otp}</div>
                        </div>
                        
                        <div class="expiry">
                            ⏱️ This code is valid for <strong>{settings.OTP_EXPIRE_MINUTES} minutes</strong> only
                        </div>
                        
                        <p style="font-size: 14px; color: #666; margin-top: 30px;">
                            If you didn't request this code, you can ignore this email. Your account remains secure.
                        </p>
                        
                        <p class="warning">
                            🔒 Never share this OTP with anyone. BareNutri staff will never ask for it.
                        </p>
                    </div>
                    
                    <div class="footer">
                        <p>© 2026 BareNutri. All rights reserved.</p>
                        <p>This is an automated email, please do not reply.</p>
                        <p style="margin-top: 10px; color: #ccc;">BareNutri | Nutrition Delivery Service</p>
                    </div>
                </div>
            </div>
        </body>
        </html>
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
