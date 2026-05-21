"""Schemas for admin operations"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel
from datetime import datetime


# Order Status Change
class OrderStatusUpdateRequest(BaseModel):
    status: str  # e.g., 'confirmed', 'shipped', 'delivered'
    notes: Optional[str] = None


class OrderTrackingEntryResponse(BaseModel):
    id: UUID
    order_id: UUID
    status: str
    changed_by_user_id: Optional[UUID]
    notes: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


class OrderDetailResponse(BaseModel):
    id: UUID
    order_number: str
    user_id: UUID
    status: str
    payment_status: str
    subtotal: float
    discount_amount: float
    shipping_amount: float
    total_amount: float
    shipping_address: Optional[Dict[str, Any]]
    payment_method: Optional[str]
    payment_id: Optional[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Customer Management
class CustomerResponse(BaseModel):
    id: UUID
    email: str
    phone: Optional[str]
    full_name: Optional[str]
    is_active: bool
    is_email_verified: bool
    is_phone_verified: bool
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    zip_code: Optional[str]
    country: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CustomerDetailResponse(BaseModel):
    id: UUID
    email: str
    phone: Optional[str]
    full_name: Optional[str]
    is_active: bool
    is_email_verified: bool
    is_phone_verified: bool
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    zip_code: Optional[str]
    country: Optional[str]
    created_at: datetime
    updated_at: datetime
    total_orders: int = 0
    total_spent: float = 0.0

    class Config:
        from_attributes = True


class CustomerStatusUpdateRequest(BaseModel):
    is_active: bool


# Inventory Management
class InventoryUpdateRequest(BaseModel):
    quantity_change: int  # Can be positive or negative
    low_stock_threshold: Optional[int] = None
    notes: Optional[str] = None


class InventoryResponse(BaseModel):
    id: UUID
    product_id: UUID
    quantity: int
    reserved_quantity: int
    low_stock_threshold: int
    available_quantity: int

    class Config:
        from_attributes = True

    @property
    def available_quantity(self) -> int:
        return self.quantity - self.reserved_quantity


# Audit Logs
class AuditLogResponse(BaseModel):
    id: UUID
    admin_user_id: UUID
    action: str
    resource_type: str
    resource_id: UUID
    old_value: Optional[Dict[str, Any]]
    new_value: Optional[Dict[str, Any]]
    notes: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


# List Responses
class OrderListAdminResponse(BaseModel):
    items: List[OrderDetailResponse]
    total: int
    skip: int
    limit: int


class CustomerListResponse(BaseModel):
    items: List[CustomerResponse]
    total: int
    skip: int
    limit: int


class InventoryListResponse(BaseModel):
    items: List[InventoryResponse]
    total: int
    skip: int
    limit: int


class AuditLogListResponse(BaseModel):
    items: List[AuditLogResponse]
    total: int
    skip: int
    limit: int
