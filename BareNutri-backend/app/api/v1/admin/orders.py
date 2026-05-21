"""Admin order management endpoints"""
from typing import Optional
from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.services.order_service import OrderService
from app.schemas.admin import (
    OrderDetailResponse,
    OrderStatusUpdateRequest,
    OrderListAdminResponse,
    OrderTrackingEntryResponse,
)
from app.models.user import User

router = APIRouter(prefix="/orders")


@router.get("", response_model=OrderListAdminResponse)
async def list_all_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    payment_status: Optional[str] = Query(None),
    user_id: Optional[UUID] = Query(None),
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="YYYY-MM-DD"),
    sort_by: str = Query("created_at", description="created_at, total_amount, status, order_number"),
    sort_order: str = Query("desc", description="asc or desc"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """List all orders with optional filters"""
    # Parse dates
    date_from_dt = None
    date_to_dt = None
    if date_from:
        date_from_dt = datetime.fromisoformat(date_from)
    if date_to:
        date_to_dt = datetime.fromisoformat(date_to)

    order_service = OrderService(db)
    orders, total = await order_service.get_admin_orders(
        skip=skip,
        limit=limit,
        status=status,
        payment_status=payment_status,
        user_id=user_id,
        date_from=date_from_dt,
        date_to=date_to_dt,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return OrderListAdminResponse(
        items=[OrderDetailResponse.from_orm(o) for o in orders],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{order_id}", response_model=OrderDetailResponse)
async def get_order_details(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get order details"""
    order_service = OrderService(db)
    order = await order_service.order_repo.get_by_id(order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )
    return OrderDetailResponse.from_orm(order)


@router.put("/{order_id}/status", response_model=OrderDetailResponse)
async def update_order_status(
    order_id: UUID,
    request: OrderStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Update order status (admin only)"""
    order_service = OrderService(db)
    updated_order = await order_service.update_order_status(
        order_id=order_id,
        new_status=request.status,
        admin_user_id=current_admin.id,
        notes=request.notes,
    )
    await db.commit()
    return OrderDetailResponse.from_orm(updated_order)


@router.get("/{order_id}/tracking", response_model=list[OrderTrackingEntryResponse])
async def get_order_tracking_history(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get order tracking history"""
    order_service = OrderService(db)
    tracking_history = await order_service.get_order_tracking_history(order_id)
    return [OrderTrackingEntryResponse.from_orm(t) for t in tracking_history]
