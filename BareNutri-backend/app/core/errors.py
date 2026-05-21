"""
Error handling and custom exceptions for rate limiting and retry mechanisms
"""
from typing import Optional
from fastapi import HTTPException, status
from datetime import datetime
from app.utils.logger import logger


class RateLimitError(HTTPException):
    """Raised when rate limit is exceeded"""
    
    def __init__(
        self,
        client_ip: str,
        endpoint: str,
        limit_info: str,
        retry_after: Optional[int] = None
    ):
        self.client_ip = client_ip
        self.endpoint = endpoint
        self.limit_info = limit_info
        self.retry_after = retry_after
        
        detail = f"Rate limit exceeded. {limit_info}"
        if retry_after:
            detail += f" Retry after {retry_after} seconds."
        
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(retry_after)} if retry_after else None,
        )
        
        # Log the rate limit violation
        logger.warning(
            f"RATE_LIMIT_EXCEEDED | "
            f"IP: {client_ip} | "
            f"Endpoint: {endpoint} | "
            f"Limit: {limit_info} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class RetryExhaustedError(Exception):
    """Raised when all retry attempts are exhausted"""
    
    def __init__(
        self,
        function_name: str,
        max_attempts: int,
        last_exception: Exception,
        total_wait_time: float
    ):
        self.function_name = function_name
        self.max_attempts = max_attempts
        self.last_exception = last_exception
        self.total_wait_time = total_wait_time
        
        message = (
            f"Retry exhausted for {function_name} after {max_attempts} attempts. "
            f"Total wait time: {total_wait_time:.2f}s. "
            f"Last error: {str(last_exception)}"
        )
        
        super().__init__(message)
        
        # Log the retry exhaustion
        logger.error(
            f"RETRY_EXHAUSTED | "
            f"Function: {function_name} | "
            f"Attempts: {max_attempts} | "
            f"Total Wait: {total_wait_time:.2f}s | "
            f"Last Error: {type(last_exception).__name__}: {str(last_exception)} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class APIClientError(Exception):
    """Raised when external API calls fail"""
    
    def __init__(
        self,
        service_name: str,
        status_code: Optional[int] = None,
        message: str = "API call failed"
    ):
        self.service_name = service_name
        self.status_code = status_code
        
        detail = f"{service_name} API Error: {message}"
        if status_code:
            detail += f" (Status: {status_code})"
        
        super().__init__(detail)
        
        logger.error(
            f"API_CLIENT_ERROR | "
            f"Service: {service_name} | "
            f"Status: {status_code or 'N/A'} | "
            f"Message: {message} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class ValidationError(HTTPException):
    """Raised when request validation fails"""
    
    def __init__(self, field: str, message: str):
        self.field = field
        
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Validation error in '{field}': {message}"
        )
        
        logger.warning(
            f"VALIDATION_ERROR | "
            f"Field: {field} | "
            f"Message: {message} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class AuthenticationError(HTTPException):
    """Raised when authentication fails"""
    
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=message,
            headers={"WWW-Authenticate": "Bearer"}
        )
        
        logger.warning(
            f"AUTHENTICATION_ERROR | "
            f"Message: {message} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class AuthorizationError(HTTPException):
    """Raised when user lacks required permissions"""
    
    def __init__(self, resource: str = "resource"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied to {resource}. Insufficient permissions."
        )
        
        logger.warning(
            f"AUTHORIZATION_ERROR | "
            f"Resource: {resource} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class ResourceNotFoundError(HTTPException):
    """Raised when requested resource is not found"""
    
    def __init__(self, resource_type: str, resource_id: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource_type} with ID '{resource_id}' not found."
        )
        
        logger.info(
            f"RESOURCE_NOT_FOUND | "
            f"Type: {resource_type} | "
            f"ID: {resource_id} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class DatabaseError(Exception):
    """Raised when database operations fail"""
    
    def __init__(self, operation: str, message: str):
        self.operation = operation
        
        detail = f"Database {operation} failed: {message}"
        super().__init__(detail)
        
        logger.error(
            f"DATABASE_ERROR | "
            f"Operation: {operation} | "
            f"Message: {message} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )


class ServiceUnavailableError(HTTPException):
    """Raised when service is temporarily unavailable"""
    
    def __init__(self, service_name: str = "Service"):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{service_name} is temporarily unavailable. Please try again later."
        )
        
        logger.error(
            f"SERVICE_UNAVAILABLE | "
            f"Service: {service_name} | "
            f"Timestamp: {datetime.utcnow().isoformat()}"
        )
