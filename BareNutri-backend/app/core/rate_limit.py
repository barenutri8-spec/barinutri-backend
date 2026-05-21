"""Rate limiting configuration and utilities"""
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, HTTPException
import time
from typing import Dict, Tuple
from app.utils.logger import logger
from app.utils.monitoring import log_rate_limit_exceeded, RateLimitMonitor
from app.core.errors import RateLimitError


# Initialize rate limiter with Redis-backed storage (optional)
# For now, using in-memory storage which resets on app restart
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["100/hour"],
    storage_uri="memory://",  # Use "redis://localhost:6379" for persistent storage
)


class RateLimitConfig:
    """Rate limiting configuration per endpoint"""
    
    # Auth endpoints - more restrictive
    AUTH_LOGIN = "5/minute"
    AUTH_REGISTER = "3/minute"
    AUTH_REFRESH = "10/minute"
    
    # Public endpoints - moderate
    PRODUCTS_LIST = "30/minute"
    PRODUCTS_DETAIL = "60/minute"
    
    # Cart endpoints - moderate
    CART_READ = "60/minute"
    CART_WRITE = "20/minute"
    
    # Orders - moderate
    ORDERS_LIST = "30/minute"
    ORDERS_CREATE = "10/minute"
    
    # Payment endpoints - restrictive
    PAYMENT_CREATE = "5/minute"
    PAYMENT_VERIFY = "10/minute"
    
    # Admin endpoints - restricted by role, moderate limits
    ADMIN_READ = "60/minute"
    ADMIN_WRITE = "20/minute"
    ADMIN_DANGEROUS = "5/minute"
    
    # Profile endpoints
    PROFILE_READ = "60/minute"
    PROFILE_WRITE = "20/minute"


class RateLimitExceptionHandler:
    """Handle rate limit exceptions gracefully"""
    
    @staticmethod
    async def rate_limit_exception_handler(request: Request, exc: RateLimitExceeded):
        """Custom handler for rate limit exceeded"""
        client_ip = request.client.host if request.client else "unknown"
        endpoint = request.url.path
        
        # Log the rate limit violation with detailed info
        log_rate_limit_exceeded(
            client_ip=client_ip,
            endpoint=endpoint,
            limit=exc.detail or "unknown",
            request_count=0,
            retry_after=60
        )
        
        logger.warning(
            f"RATE_LIMIT_VIOLATED | "
            f"IP: {client_ip} | "
            f"Endpoint: {endpoint} | "
            f"Method: {request.method}"
        )
        
        # Raise custom error with structured logging
        raise RateLimitError(
            client_ip=client_ip,
            endpoint=endpoint,
            limit_info=exc.detail or "Rate limit exceeded",
            retry_after=60
        )
