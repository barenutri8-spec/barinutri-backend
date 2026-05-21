"""
Enhanced logging module for rate limiting, retry, and error tracking
"""
import logging
import json
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path


# Create logs directory if it doesn't exist
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)


class JSONFormatter(logging.Formatter):
    """Format logs as JSON for better parsing and analysis"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


def setup_rate_limit_logger() -> logging.Logger:
    """Setup dedicated logger for rate limiting events"""
    logger = logging.getLogger("rate_limit")
    logger.setLevel(logging.DEBUG)
    
    # File handler - all rate limit events
    fh = logging.FileHandler(LOGS_DIR / "rate_limit.log")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(JSONFormatter())
    
    # File handler - rate limit warnings only
    fh_warn = logging.FileHandler(LOGS_DIR / "rate_limit_violations.log")
    fh_warn.setLevel(logging.WARNING)
    fh_warn.setFormatter(JSONFormatter())
    
    logger.addHandler(fh)
    logger.addHandler(fh_warn)
    
    return logger


def setup_retry_logger() -> logging.Logger:
    """Setup dedicated logger for retry operations"""
    logger = logging.getLogger("retry")
    logger.setLevel(logging.DEBUG)
    
    # File handler - all retry events
    fh = logging.FileHandler(LOGS_DIR / "retry.log")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(JSONFormatter())
    
    # File handler - retry failures only
    fh_err = logging.FileHandler(LOGS_DIR / "retry_errors.log")
    fh_err.setLevel(logging.ERROR)
    fh_err.setFormatter(JSONFormatter())
    
    logger.addHandler(fh)
    logger.addHandler(fh_err)
    
    return logger


def setup_error_logger() -> logging.Logger:
    """Setup dedicated logger for all errors"""
    logger = logging.getLogger("errors")
    logger.setLevel(logging.DEBUG)
    
    # File handler - all errors
    fh = logging.FileHandler(LOGS_DIR / "errors.log")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(JSONFormatter())
    
    logger.addHandler(fh)
    
    return logger


# Initialize loggers
rate_limit_logger = setup_rate_limit_logger()
retry_logger = setup_retry_logger()
error_logger = setup_error_logger()


class RateLimitMonitor:
    """Monitor and log rate limit events"""
    
    @staticmethod
    def log_rate_limit_exceeded(
        client_ip: str,
        endpoint: str,
        limit: str,
        request_count: int,
        retry_after: Optional[int] = None
    ):
        """Log when rate limit is exceeded"""
        rate_limit_logger.warning(
            f"Rate limit exceeded | "
            f"IP: {client_ip} | "
            f"Endpoint: {endpoint} | "
            f"Limit: {limit} | "
            f"Request Count: {request_count} | "
            f"Retry After: {retry_after}s"
        )
    
    @staticmethod
    def log_rate_limit_warning(
        client_ip: str,
        endpoint: str,
        current_count: int,
        limit: int
    ):
        """Log when rate limit is approaching"""
        rate_limit_logger.info(
            f"Rate limit approaching | "
            f"IP: {client_ip} | "
            f"Endpoint: {endpoint} | "
            f"Current: {current_count}/{limit}"
        )
    
    @staticmethod
    def log_rate_limit_reset(
        client_ip: str,
        endpoint: str
    ):
        """Log when rate limit is reset"""
        rate_limit_logger.debug(
            f"Rate limit reset | "
            f"IP: {client_ip} | "
            f"Endpoint: {endpoint}"
        )


class RetryMonitor:
    """Monitor and log retry operations"""
    
    @staticmethod
    def log_retry_attempt(
        function_name: str,
        attempt: int,
        max_attempts: int,
        exception: Optional[Exception] = None
    ):
        """Log retry attempt"""
        retry_logger.info(
            f"Retry attempt | "
            f"Function: {function_name} | "
            f"Attempt: {attempt}/{max_attempts} | "
            f"Exception: {type(exception).__name__ if exception else 'N/A'}"
        )
    
    @staticmethod
    def log_retry_success(
        function_name: str,
        attempt: int,
        wait_time: float
    ):
        """Log successful retry"""
        retry_logger.info(
            f"Retry successful | "
            f"Function: {function_name} | "
            f"Attempt: {attempt} | "
            f"Wait Time: {wait_time:.2f}s"
        )
    
    @staticmethod
    def log_retry_exhausted(
        function_name: str,
        max_attempts: int,
        last_exception: Exception,
        total_wait_time: float
    ):
        """Log when all retries are exhausted"""
        retry_logger.error(
            f"Retry exhausted | "
            f"Function: {function_name} | "
            f"Attempts: {max_attempts} | "
            f"Exception: {type(last_exception).__name__}: {str(last_exception)} | "
            f"Total Wait: {total_wait_time:.2f}s"
        )


class ErrorMonitor:
    """Monitor and log errors"""
    
    @staticmethod
    def log_validation_error(field: str, message: str, value: Optional[Any] = None):
        """Log validation errors"""
        error_logger.warning(
            f"Validation error | "
            f"Field: {field} | "
            f"Message: {message} | "
            f"Value: {value}"
        )
    
    @staticmethod
    def log_authentication_error(username: Optional[str] = None, reason: str = "Unknown"):
        """Log authentication errors"""
        error_logger.warning(
            f"Authentication error | "
            f"Username: {username or 'N/A'} | "
            f"Reason: {reason}"
        )
    
    @staticmethod
    def log_authorization_error(user_id: str, resource: str, action: str):
        """Log authorization errors"""
        error_logger.warning(
            f"Authorization error | "
            f"User ID: {user_id} | "
            f"Resource: {resource} | "
            f"Action: {action}"
        )
    
    @staticmethod
    def log_database_error(operation: str, query: Optional[str] = None, error: Optional[str] = None):
        """Log database errors"""
        error_logger.error(
            f"Database error | "
            f"Operation: {operation} | "
            f"Query: {query or 'N/A'} | "
            f"Error: {error or 'Unknown'}"
        )
    
    @staticmethod
    def log_api_error(service: str, endpoint: str, status_code: int, error: str):
        """Log external API errors"""
        error_logger.error(
            f"API error | "
            f"Service: {service} | "
            f"Endpoint: {endpoint} | "
            f"Status: {status_code} | "
            f"Error: {error}"
        )
    
    @staticmethod
    def log_service_error(service: str, operation: str, error: str, context: Optional[Dict] = None):
        """Log service layer errors"""
        error_logger.error(
            f"Service error | "
            f"Service: {service} | "
            f"Operation: {operation} | "
            f"Error: {error} | "
            f"Context: {context or {}}"
        )


# Convenience functions
def log_rate_limit_exceeded(
    client_ip: str,
    endpoint: str,
    limit: str,
    request_count: int,
    retry_after: Optional[int] = None
):
    """Convenience function for logging rate limit exceeded"""
    RateLimitMonitor.log_rate_limit_exceeded(
        client_ip, endpoint, limit, request_count, retry_after
    )


def log_retry_attempt(
    function_name: str,
    attempt: int,
    max_attempts: int,
    exception: Optional[Exception] = None
):
    """Convenience function for logging retry attempts"""
    RetryMonitor.log_retry_attempt(function_name, attempt, max_attempts, exception)


def log_retry_exhausted(
    function_name: str,
    max_attempts: int,
    last_exception: Exception,
    total_wait_time: float
):
    """Convenience function for logging retry exhausted"""
    RetryMonitor.log_retry_exhausted(
        function_name, max_attempts, last_exception, total_wait_time
    )
