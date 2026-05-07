from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import asc, desc, func, or_, select
from uuid import UUID
from decimal import Decimal
from typing import Optional

from app.db.session import get_db
from app.services.product_service import ProductService
from app.schemas.product import (
    ProductCreate, ProductUpdate, ProductResponse, ProductListResponse,
    CategoryCreate, CategoryResponse, CategoryListResponse,
)
from app.models.product import Category
from app.core.dependencies import get_current_admin
from fastapi import HTTPException

router = APIRouter()


# ── Categories ────────────────────────────────────────────────────────────────

@router.get("/categories", response_model=CategoryListResponse, summary="List categories")
async def list_categories(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    parent_id: Optional[UUID] = Query(None),
    include_inactive: bool = Query(False),
    sort_by: str = Query("name", pattern="^(name|created_at)$"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
):
    query = select(Category)
    count_query = select(func.count(Category.id))

    filters = []
    if not include_inactive:
        filters.append(Category.is_active == True)
    if search:
        search_term = f"%{search}%"
        filters.append(or_(Category.name.ilike(search_term), Category.slug.ilike(search_term)))
    if parent_id:
        filters.append(Category.parent_id == parent_id)

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    sort_column = Category.created_at if sort_by == "created_at" else Category.name
    query = query.order_by(desc(sort_column) if sort_order == "desc" else asc(sort_column))
    query = query.offset((page - 1) * limit).limit(limit)

    total = await db.scalar(count_query) or 0
    result = await db.execute(query)
    return CategoryListResponse(
        items=result.scalars().all(),
        total=total,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit,
    )


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=201,
    summary="Create a category (admin only)",
)
async def create_category(
    data: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
):
    # Check slug is unique
    existing = await db.execute(select(Category).where(Category.slug == data.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Category slug already exists")

    category = Category(**data.model_dump())
    db.add(category)
    await db.flush()
    await db.refresh(category)
    return category


@router.get("/categories/{category_id}", response_model=CategoryResponse, summary="Get a category")
async def get_category(category_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).where(Category.id == category_id))
    category = result.scalar_one_or_none()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


# ── Products ──────────────────────────────────────────────────────────────────

@router.get("/", response_model=ProductListResponse, summary="List products")
async def list_products(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    category_id: Optional[UUID] = Query(None),
    category_slug: Optional[str] = Query(None),
    min_price: Optional[Decimal] = Query(None, ge=0),
    max_price: Optional[Decimal] = Query(None, ge=0),
    is_featured: Optional[bool] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|name|price)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
):
    service = ProductService(db)
    return await service.get_products(
        page=page,
        limit=limit,
        search=search,
        category_id=category_id,
        category_slug=category_slug,
        min_price=min_price,
        max_price=max_price,
        is_featured=is_featured,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{product_id}", response_model=ProductResponse, summary="Get a product")
async def get_product(product_id: UUID, db: AsyncSession = Depends(get_db)):
    service = ProductService(db)
    return await service.get_product(product_id)


@router.post("/", response_model=ProductResponse, status_code=201, summary="Create a product (admin only)")
async def create_product(
    data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
):
    service = ProductService(db)
    return await service.create_product(data)


@router.put("/{product_id}", response_model=ProductResponse, summary="Update a product (admin only)")
async def update_product(
    product_id: UUID,
    data: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
):
    service = ProductService(db)
    return await service.update_product(product_id, data)
