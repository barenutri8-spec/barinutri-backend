from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse

from app.config import settings
from app.db.session import engine
from app.db.base import Base
from app.api.v1 import auth, products, cart, orders, payments, profile
from app.api.v1.admin import dashboard, reports, orders as admin_orders, customers, inventory, audit_logs
from app.utils.logger import logger
from app.core.rate_limit import limiter
from app.core.errors import (
    RateLimitError,
    RetryExhaustedError,
    AuthenticationError,
    AuthorizationError,
    ResourceNotFoundError,
    ValidationError,
    DatabaseError,
    ServiceUnavailableError,
)
from slowapi.errors import RateLimitExceeded
from app.utils.monitoring import ErrorMonitor


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up BareNutri Backend...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    logger.info("Shutting down BareNutri Backend...")
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="BareNutri Event-Driven Backend API",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Add rate limiter state
app.state.limiter = limiter

# Add custom exception handlers
@app.exception_handler(RateLimitExceeded)
async def slowapi_rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Handle slowapi rate limit errors"""
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "message": "Too many requests. Please try again later.",
            "detail": str(exc.detail)
        }
    )


@app.exception_handler(RateLimitError)
async def rate_limit_error_handler(request: Request, exc: RateLimitError):
    """Handle rate limit errors"""
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "message": exc.detail,
            "timestamp": logger.get_timestamp() if hasattr(logger, 'get_timestamp') else None,
        },
        headers=exc.headers or {}
    )


@app.exception_handler(RetryExhaustedError)
async def retry_exhausted_handler(request: Request, exc: RetryExhaustedError):
    """Handle retry exhausted errors"""
    ErrorMonitor.log_service_error(
        service="retry",
        operation=exc.function_name,
        error=str(exc.last_exception),
        context={"max_attempts": exc.max_attempts, "total_wait": exc.total_wait_time}
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": "service_unavailable",
            "message": "Operation failed after multiple retry attempts. Please try again later.",
            "details": {
                "function": exc.function_name,
                "attempts": exc.max_attempts,
            }
        }
    )


@app.exception_handler(AuthenticationError)
async def auth_error_handler(request: Request, exc: AuthenticationError):
    """Handle authentication errors"""
    return JSONResponse(
        status_code=401,
        content={"error": "authentication_failed", "message": exc.detail}
    )


@app.exception_handler(AuthorizationError)
async def authz_error_handler(request: Request, exc: AuthorizationError):
    """Handle authorization errors"""
    return JSONResponse(
        status_code=403,
        content={"error": "access_denied", "message": exc.detail}
    )


@app.exception_handler(ResourceNotFoundError)
async def not_found_handler(request: Request, exc: ResourceNotFoundError):
    """Handle not found errors"""
    return JSONResponse(
        status_code=404,
        content={"error": "not_found", "message": exc.detail}
    )


@app.exception_handler(ValidationError)
async def validation_error_handler(request: Request, exc: ValidationError):
    """Handle validation errors"""
    return JSONResponse(
        status_code=400,
        content={"error": "validation_error", "message": exc.detail}
    )


@app.exception_handler(DatabaseError)
async def database_error_handler(request: Request, exc: DatabaseError):
    """Handle database errors"""
    logger.error(f"Database error: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "database_error",
            "message": "A database error occurred. Please try again later."
        }
    )


@app.exception_handler(ServiceUnavailableError)
async def service_unavailable_handler(request: Request, exc: ServiceUnavailableError):
    """Handle service unavailable errors"""
    return JSONResponse(
        status_code=503,
        content={"error": "service_unavailable", "message": exc.detail}
    )


@app.exception_handler(Exception)
async def general_error_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions"""
    error_id = f"{request.client.host}_{int(__import__('time').time() * 1000)}" if request.client else "unknown"
    
    logger.error(
        f"UNHANDLED_EXCEPTION | "
        f"Error ID: {error_id} | "
        f"Path: {request.url.path} | "
        f"Method: {request.method} | "
        f"Type: {type(exc).__name__} | "
        f"Message: {str(exc)}"
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred. Please try again later.",
            "error_id": error_id
        }
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(products.router, prefix="/api/v1/products", tags=["Products"])
app.include_router(cart.router, prefix="/api/v1/cart", tags=["Cart"])
app.include_router(orders.router, prefix="/api/v1/orders", tags=["Orders"])
app.include_router(payments.router, prefix="/api/v1/payments", tags=["Payments"])
app.include_router(profile.router, prefix="/api/v1", tags=["Profile"])

# Admin routers
app.include_router(dashboard.router, prefix="/api/v1/admin", tags=["Admin-Dashboard"])
app.include_router(reports.router, prefix="/api/v1/admin", tags=["Admin-Reports"])
app.include_router(admin_orders.router, prefix="/api/v1/admin", tags=["Admin-Orders"])
app.include_router(customers.router, prefix="/api/v1/admin", tags=["Admin-Customers"])
app.include_router(inventory.router, prefix="/api/v1/admin", tags=["Admin-Inventory"])
app.include_router(audit_logs.router, prefix="/api/v1/admin", tags=["Admin-Audit"])


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "version": settings.APP_VERSION}
