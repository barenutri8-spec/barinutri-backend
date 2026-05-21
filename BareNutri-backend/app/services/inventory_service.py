"""Inventory management service"""
from typing import Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from sqlalchemy import select
from app.models.inventory import Inventory
from app.models.product import Product
from app.utils.logger import logger


class InventoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all_inventory(
        self,
        skip: int = 0,
        limit: int = 100,
        include_low_stock: bool = False,
    ) -> tuple[List[Inventory], int]:
        """Get all inventory items with optional low stock filter"""
        stmt = select(Inventory)
        
        if include_low_stock:
            stmt = stmt.where(Inventory.quantity <= Inventory.low_stock_threshold)
        
        stmt = stmt.offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        items = result.scalars().all()

        # Get total count
        count_stmt = select(Inventory)
        if include_low_stock:
            count_stmt = count_stmt.where(Inventory.quantity <= Inventory.low_stock_threshold)
        count_result = await self.db.execute(count_stmt)
        total = len(count_result.scalars().all())

        return items, total

    async def get_inventory_by_product(self, product_id: UUID) -> Optional[Inventory]:
        """Get inventory for a specific product"""
        stmt = select(Inventory).where(Inventory.product_id == product_id)
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def update_inventory(
        self,
        product_id: UUID,
        quantity_change: int,
        low_stock_threshold: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> Inventory:
        """Update inventory quantity"""
        # Get inventory
        inventory = await self.get_inventory_by_product(product_id)
        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found for this product"
            )

        # Check if product exists
        stmt = select(Product).where(Product.id == product_id)
        result = await self.db.execute(stmt)
        product = result.scalars().first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )

        old_quantity = inventory.quantity
        new_quantity = old_quantity + quantity_change

        # Prevent negative stock (optional, depending on business logic)
        if new_quantity < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reduce stock below 0. Current: {old_quantity}, Change: {quantity_change}"
            )

        inventory.quantity = new_quantity
        if low_stock_threshold is not None:
            inventory.low_stock_threshold = low_stock_threshold

        self.db.add(inventory)
        await self.db.flush()

        logger.info(
            f"Inventory updated for product {product_id}: {old_quantity} -> {new_quantity}"
        )

        return inventory

    async def set_reserved_quantity(
        self,
        product_id: UUID,
        quantity: int,
    ) -> Inventory:
        """Set reserved quantity for a product"""
        inventory = await self.get_inventory_by_product(product_id)
        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found for this product"
            )

        if quantity > inventory.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reserve more than available. Available: {inventory.quantity}, Requested: {quantity}"
            )

        inventory.reserved_quantity = quantity
        self.db.add(inventory)
        await self.db.flush()

        return inventory

    async def get_available_quantity(self, product_id: UUID) -> int:
        """Get available quantity (total - reserved)"""
        inventory = await self.get_inventory_by_product(product_id)
        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found for this product"
            )

        return inventory.quantity - inventory.reserved_quantity

    async def is_low_stock(self, product_id: UUID) -> bool:
        """Check if product is low in stock"""
        inventory = await self.get_inventory_by_product(product_id)
        if not inventory:
            return False

        return inventory.quantity <= inventory.low_stock_threshold
