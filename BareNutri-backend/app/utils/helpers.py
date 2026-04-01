import uuid
import re
from datetime import datetime, timezone


def generate_uuid() -> str:
    return str(uuid.uuid4())


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = re.sub(r"^-+|-+$", "", text)
    return text


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def format_phone(phone: str) -> str:
    """Normalize phone to E.164 format."""
    phone = re.sub(r"[^\d+]", "", phone)
    if not phone.startswith("+"):
        phone = f"+91{phone}"  # Default to India
    return phone


def paginate(query_result: list, page: int = 1, page_size: int = 20) -> dict:
    total = len(query_result)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "data": query_result[start:end],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }
