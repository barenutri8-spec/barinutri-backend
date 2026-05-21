from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional

from app.db.session import get_db
from app.services.order_service import OrderService
from app.schemas.order import OrderCreate, OrderListResponse, OrderResponse
from app.schemas.tracking import OrderTrackingResponse
from app.core.dependencies import get_current_user

router = APIRouter()


@router.post(
    "/",
    response_model=OrderResponse,
    status_code=201,
    summary="Place an order",
    description="Place a new order. After creating, call `POST /payments/orders/{order_id}/initiate` to start payment.",
)
async def create_order(
    data: OrderCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = OrderService(db)
    return await service.create_order(current_user.id, data)


@router.get("/", response_model=OrderListResponse, summary="My orders", description="Get paginated orders placed by the current user.")
async def list_orders(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    payment_status: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|total_amount|status)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = OrderService(db)
    return await service.get_user_orders(
        current_user.id,
        page=page,
        limit=limit,
        status=status,
        payment_status=payment_status,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{order_id}", response_model=OrderResponse, summary="Get order details")
async def get_order(
    order_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = OrderService(db)
    return await service.get_order(order_id, current_user.id)


@router.get("/{order_id}/tracking", response_model=list[OrderTrackingResponse], summary="Track order status")
async def get_order_tracking(
    order_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get order tracking history (status updates over time)"""
    service = OrderService(db)
    # Verify user owns this order
    order = await service.get_order(order_id, current_user.id)
    # Get tracking history
    tracking_history = await service.get_order_tracking_history(order_id)
    return [OrderTrackingResponse.from_orm(t) for t in tracking_history]
