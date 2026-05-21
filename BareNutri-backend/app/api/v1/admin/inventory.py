"""Admin inventory management endpoints"""
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.services.inventory_service import InventoryService
from app.services.audit_service import AuditService
from app.schemas.admin import (
    InventoryResponse,
    InventoryUpdateRequest,
    InventoryListResponse,
)
from app.models.user import User

router = APIRouter(prefix="/inventory")


@router.get("", response_model=InventoryListResponse)
async def list_inventory(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    include_low_stock: bool = Query(False, description="Only show low stock items"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """List all inventory items"""
    inventory_service = InventoryService(db)
    items, total = await inventory_service.get_all_inventory(
        skip=skip,
        limit=limit,
        include_low_stock=include_low_stock,
    )

    return InventoryListResponse(
        items=[InventoryResponse.from_orm(i) for i in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.put("/{product_id}", response_model=InventoryResponse)
async def update_inventory(
    product_id: UUID,
    request: InventoryUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Update product inventory"""
    inventory_service = InventoryService(db)
    inventory = await inventory_service.get_inventory_by_product(product_id)
    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory not found for this product"
        )

    old_quantity = inventory.quantity
    updated_inventory = await inventory_service.update_inventory(
        product_id=product_id,
        quantity_change=request.quantity_change,
        low_stock_threshold=request.low_stock_threshold,
    )

    # Log audit
    audit_service = AuditService(db)
    await audit_service.log_inventory_update(
        admin_user_id=current_admin.id,
        product_id=product_id,
        old_quantity=old_quantity,
        new_quantity=updated_inventory.quantity,
        notes=request.notes,
    )

    await db.commit()
    return InventoryResponse.from_orm(updated_inventory)


@router.get("/low-stock/list", response_model=InventoryListResponse)
async def get_low_stock_items(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get all low stock items"""
    inventory_service = InventoryService(db)
    items, total = await inventory_service.get_all_inventory(
        skip=skip,
        limit=limit,
        include_low_stock=True,
    )

    return InventoryListResponse(
        items=[InventoryResponse.from_orm(i) for i in items],
        total=total,
        skip=skip,
        limit=limit,
    )
