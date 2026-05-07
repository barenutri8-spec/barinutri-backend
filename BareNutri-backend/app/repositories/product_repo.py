from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import selectinload
from typing import Optional, List
from uuid import UUID
from decimal import Decimal

from app.models.product import Product, Category


class ProductRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, product_id: UUID) -> Optional[Product]:
        result = await self.db.execute(
            select(Product).where(Product.id == product_id).options(selectinload(Product.category))
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Product]:
        result = await self.db.execute(select(Product).where(Product.slug == slug))
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 20, active_only: bool = True) -> List[Product]:
        query = select(Product)
        if active_only:
            query = query.where(Product.is_active == True)
        query = query.offset(skip).limit(limit)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def list_products(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        category_id: Optional[UUID] = None,
        category_slug: Optional[str] = None,
        min_price: Optional[Decimal] = None,
        max_price: Optional[Decimal] = None,
        is_featured: Optional[bool] = None,
        active_only: bool = True,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[List[Product], int]:
        query = select(Product).options(selectinload(Product.category))
        count_query = select(func.count(Product.id))

        if category_slug:
            query = query.join(Category)
            count_query = count_query.join(Category, Product.category_id == Category.id)

        filters = []
        if active_only:
            filters.append(Product.is_active == True)
        if search:
            search_term = f"%{search}%"
            filters.append(or_(Product.name.ilike(search_term), Product.description.ilike(search_term), Product.slug.ilike(search_term)))
        if category_id:
            filters.append(Product.category_id == category_id)
        if category_slug:
            filters.append(Category.slug == category_slug)
        if min_price is not None:
            filters.append(Product.price >= min_price)
        if max_price is not None:
            filters.append(Product.price <= max_price)
        if is_featured is not None:
            filters.append(Product.is_featured == is_featured)

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        sort_columns = {
            "created_at": Product.created_at,
            "name": Product.name,
            "price": Product.price,
        }
        sort_column = sort_columns.get(sort_by, Product.created_at)
        query = query.order_by(desc(sort_column) if sort_order == "desc" else asc(sort_column))
        query = query.offset((page - 1) * limit).limit(limit)

        total = await self.db.scalar(count_query)
        result = await self.db.execute(query)
        return result.scalars().all(), total or 0

    async def create(self, **kwargs) -> Product:
        product = Product(**kwargs)
        self.db.add(product)
        await self.db.flush()
        await self.db.refresh(product)
        return product

    async def update(self, product: Product, **kwargs) -> Product:
        for key, value in kwargs.items():
            setattr(product, key, value)
        await self.db.flush()
        await self.db.refresh(product)
        return product
