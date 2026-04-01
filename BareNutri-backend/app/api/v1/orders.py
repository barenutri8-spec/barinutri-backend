from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import List

from app.db.session import get_db
from app.services.order_service import OrderService
from app.schemas.order import OrderCreate, OrderResponse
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


@router.get("/", response_model=List[OrderResponse], summary="My orders", description="Get all orders placed by the current user, latest first.")
async def list_orders(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = OrderService(db)
    return await service.get_user_orders(current_user.id)


@router.get("/{order_id}", response_model=OrderResponse, summary="Get order details")
async def get_order(
    order_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = OrderService(db)
    return await service.get_order(order_id, current_user.id)
