import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM")

print(f"Testing SMTP Connection...")
print(f"Host: {SMTP_HOST}:{SMTP_PORT}")
print(f"User: {SMTP_USER}")
print(f"From: {EMAIL_FROM}")
print()

try:
    print("1. Connecting to SMTP server...")
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        print("   ✓ Connected")
        
        print("2. Starting TLS...")
        server.starttls()
        print("   ✓ TLS enabled")
        
        print("3. Logging in...")
        server.login(SMTP_USER, SMTP_PASSWORD)
        print("   ✓ Login successful")
        
        print("4. Sending test email...")
        subject = "Test Email from BareNutri"
        body = "<h1>Test</h1><p>This is a test email</p>"
        
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = EMAIL_FROM
        msg["To"] = SMTP_USER  # Send to yourself
        msg.attach(MIMEText(body, "html"))
        
        server.sendmail(EMAIL_FROM, SMTP_USER, msg.as_string())
        print("   ✓ Email sent successfully!")
        
    print("\n✅ All tests passed! SMTP is working correctly.")
    
except smtplib.SMTPAuthenticationError as e:
    print(f"\n❌ Authentication Error: {e}")
    print("   - Check SMTP_USER and SMTP_PASSWORD in .env")
    print("   - Make sure you're using an App-Specific Password (not your regular password)")
    
except smtplib.SMTPException as e:
    print(f"\n❌ SMTP Error: {e}")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
