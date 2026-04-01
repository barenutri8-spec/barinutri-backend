from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.product_repo import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse
from app.cache.cache_service import CacheService
from app.core.constants import CacheKey, CacheTTL


class ProductService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ProductRepository(db)
        self.cache = CacheService()

    async def get_products(self, skip: int = 0, limit: int = 20):
        return await self.repo.get_all(skip=skip, limit=limit)

    async def get_product(self, product_id):
        cache_key = f"{CacheKey.PRODUCT}{product_id}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        product = await self.repo.get_by_id(product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

        await self.cache.set(cache_key, product, ttl=CacheTTL.MEDIUM)
        return product

    async def create_product(self, data: ProductCreate):
        existing = await self.repo.get_by_slug(data.slug)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists")
        return await self.repo.create(**data.model_dump())

    async def update_product(self, product_id, data: ProductUpdate):
        product = await self.repo.get_by_id(product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        return await self.repo.update(product, **data.model_dump(exclude_unset=True))
