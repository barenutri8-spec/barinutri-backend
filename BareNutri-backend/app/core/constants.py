# User roles
class UserRole:
    ADMIN = "admin"
    CUSTOMER = "customer"
    VENDOR = "vendor"


# Token types
class TokenType:
    ACCESS = "access"
    REFRESH = "refresh"


# Order statuses
class OrderStatus:
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


# Payment statuses
class PaymentStatus:
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


# Cache TTL (seconds)
class CacheTTL:
    SHORT = 300        # 5 minutes
    MEDIUM = 1800      # 30 minutes
    LONG = 86400       # 24 hours
    OTP = 300          # 5 minutes


# Cache key prefixes
class CacheKey:
    OTP = "otp:"
    USER = "user:"
    PRODUCT = "product:"
    CART = "cart:"


# Audit actions
class AuditAction:
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    USER_DELETED = "user_deleted"
    USER_ACTIVATED = "user_activated"
    USER_DEACTIVATED = "user_deactivated"
    ORDER_STATUS_CHANGED = "order_status_changed"
    ORDER_PAYMENT_STATUS_CHANGED = "order_payment_status_changed"
    INVENTORY_UPDATED = "inventory_updated"
    PRODUCT_CREATED = "product_created"
    PRODUCT_UPDATED = "product_updated"
    PRODUCT_DELETED = "product_deleted"
