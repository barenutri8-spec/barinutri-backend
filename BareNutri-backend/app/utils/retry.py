"""Retry decorator and utilities for resilient API calls"""
from functools import wraps
from typing import Type, Callable, Any
import asyncio
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    retry_if_result,
    RetryError,
)
from app.utils.logger import logger
from app.utils.monitoring import log_retry_attempt, log_retry_exhausted, RetryMonitor
from app.core.errors import RetryExhaustedError


def async_retry(
    max_attempts: int = 3,
    backoff_factor: float = 1.0,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
):
    """
    Async retry decorator with exponential backoff.
    
    Args:
        max_attempts: Maximum number of retry attempts
        backoff_factor: Exponential backoff multiplier
        exceptions: Tuple of exception types to catch and retry
    
    Example:
        @async_retry(max_attempts=3, exceptions=(ConnectionError, TimeoutError))
        async def fetch_data():
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        @retry(
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential(multiplier=backoff_factor),
            retry=retry_if_exception_type(exceptions),
            reraise=True,
        )
        async def wrapper(*args, **kwargs) -> Any:
            attempt = wrapper.retry.statistics.get("attempt_number", 1)
            try:
                logger.info(f"Executing {func.__name__} (attempt {attempt}/{max_attempts})")
                result = await func(*args, **kwargs)
                return result
            except exceptions as e:
                logger.warning(
                    f"Attempt {attempt} failed for {func.__name__}: {str(e)}"
                )
                raise
        
        return wrapper
    return decorator


def sync_retry(
    max_attempts: int = 3,
    backoff_factor: float = 1.0,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
):
    """
    Sync retry decorator with exponential backoff.
    
    Args:
        max_attempts: Maximum number of retry attempts
        backoff_factor: Exponential backoff multiplier
        exceptions: Tuple of exception types to catch and retry
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        @retry(
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential(multiplier=backoff_factor),
            retry=retry_if_exception_type(exceptions),
            reraise=True,
        )
        def wrapper(*args, **kwargs) -> Any:
            attempt = wrapper.retry.statistics.get("attempt_number", 1)
            try:
                logger.info(f"Executing {func.__name__} (attempt {attempt}/{max_attempts})")
                result = func(*args, **kwargs)
                return result
            except exceptions as e:
                logger.warning(
                    f"Attempt {attempt} failed for {func.__name__}: {str(e)}"
                )
                raise
        
        return wrapper
    return decorator
