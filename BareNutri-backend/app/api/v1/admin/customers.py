"""Admin customer management endpoints"""
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.services.customer_service import CustomerService
from app.services.audit_service import AuditService
from app.schemas.admin import (
    CustomerResponse,
    CustomerDetailResponse,
    CustomerStatusUpdateRequest,
    CustomerListResponse,
)
from app.models.user import User

router = APIRouter(prefix="/customers")


@router.get("", response_model=CustomerListResponse)
async def list_customers(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = Query(None, description="Search by name, email, or phone"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """List all customers"""
    customer_service = CustomerService(db)
    customers, total = await customer_service.get_all_customers(
        skip=skip,
        limit=limit,
        search=search,
    )

    return CustomerListResponse(
        items=[CustomerResponse.from_orm(c) for c in customers],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{user_id}", response_model=CustomerDetailResponse)
async def get_customer_details(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get detailed customer information"""
    customer_service = CustomerService(db)
    customer = await customer_service.get_customer_details(user_id)
    
    # TODO: Get total orders and total spent from OrderRepository
    return CustomerDetailResponse.from_orm(customer)


@router.put("/{user_id}/status", response_model=CustomerResponse)
async def update_customer_status(
    user_id: UUID,
    request: CustomerStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Activate or deactivate a customer"""
    customer_service = CustomerService(db)
    customer = await customer_service.get_customer_details(user_id)
    
    old_is_active = customer.is_active
    updated_customer = await customer_service.toggle_user_active_status(
        user_id=user_id,
        is_active=request.is_active,
    )

    # Log audit
    audit_service = AuditService(db)
    await audit_service.log_user_status_change(
        admin_user_id=current_admin.id,
        user_id=user_id,
        old_is_active=old_is_active,
        new_is_active=request.is_active,
    )

    await db.commit()
    return CustomerResponse.from_orm(updated_customer)
