from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID
from decimal import Decimal
from datetime import datetime


class CategoryBase(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    image_url: Optional[str] = None


class CategoryCreate(CategoryBase):
    parent_id: Optional[UUID] = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary": "Protein Supplements",
                    "value": {
                        "name": "Protein Supplements",
                        "slug": "protein-supplements",
                        "description": "Whey, plant-based and other protein powders",
                        "image_url": None,
                        "parent_id": None
                    }
                },
                {
                    "summary": "Vitamins & Minerals",
                    "value": {
                        "name": "Vitamins & Minerals",
                        "slug": "vitamins-minerals",
                        "description": "Daily multivitamins and essential minerals",
                        "image_url": None,
                        "parent_id": None
                    }
                },
                {
                    "summary": "Health Foods",
                    "value": {
                        "name": "Health Foods",
                        "slug": "health-foods",
                        "description": "Organic snacks, superfoods and nut butters",
                        "image_url": None,
                        "parent_id": None
                    }
                },
                {
                    "summary": "Sports Nutrition",
                    "value": {
                        "name": "Sports Nutrition",
                        "slug": "sports-nutrition",
                        "description": "Pre-workout, BCAA, creatine and recovery supplements",
                        "image_url": None,
                        "parent_id": None
                    }
                },
                {
                    "summary": "Weight Management",
                    "value": {
                        "name": "Weight Management",
                        "slug": "weight-management",
                        "description": "Fat burners, meal replacements and appetite control",
                        "image_url": None,
                        "parent_id": None
                    }
                },
                {
                    "summary": "Gut Health",
                    "value": {
                        "name": "Gut Health",
                        "slug": "gut-health",
                        "description": "Probiotics, prebiotics and digestive enzyme supplements",
                        "image_url": None,
                        "parent_id": None
                    }
                }
            ]
        }
    }


class CategoryResponse(CategoryBase):
    id: UUID
    parent_id: Optional[UUID] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CategoryListResponse(BaseModel):
    items: List[CategoryResponse]
    total: int
    page: int
    limit: int
    pages: int


class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: Decimal = Field(..., gt=0)
    discount_price: Optional[Decimal] = None
    category_id: Optional[UUID] = None
    images: List[str] = []
    nutritional_info: Dict[str, Any] = {}
    tags: List[str] = []
    sku: Optional[str] = None
    weight_grams: Optional[int] = None


class ProductCreate(ProductBase):
    slug: str

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary": "Peanut Butter",
                    "value": {
                        "name": "Organic Peanut Butter",
                        "slug": "organic-peanut-butter-500g",
                        "description": "100% natural organic peanut butter with no added sugar or preservatives",
                        "price": 349.00,
                        "discount_price": 299.00,
                        "category_id": None,
                        "images": [
                            "https://res.cloudinary.com/barenutr/image/upload/peanut-butter.jpg"
                        ],
                        "nutritional_info": {
                            "serving_size": "30g",
                            "calories": 188,
                            "protein_g": 8,
                            "carbohydrates_g": 6,
                            "fat_g": 16,
                            "fiber_g": 2,
                            "sugar_g": 1.5,
                            "sodium_mg": 5
                        },
                        "tags": ["organic", "protein", "vegan", "gluten-free"],
                        "sku": "BN-PB-500G-ORG",
                        "weight_grams": 500
                    }
                },
                {
                    "summary": "Whey Protein Powder",
                    "value": {
                        "name": "Whey Protein Chocolate",
                        "slug": "whey-protein-chocolate-1kg",
                        "description": "Premium whey protein with 24g protein per serving, rich chocolate flavour",
                        "price": 1999.00,
                        "discount_price": 1699.00,
                        "category_id": None,
                        "images": [
                            "https://res.cloudinary.com/barenutr/image/upload/whey-protein.jpg"
                        ],
                        "nutritional_info": {
                            "serving_size": "33g",
                            "calories": 130,
                            "protein_g": 24,
                            "carbohydrates_g": 4,
                            "fat_g": 2,
                            "fiber_g": 1,
                            "sugar_g": 2,
                            "sodium_mg": 80
                        },
                        "tags": ["whey", "protein", "chocolate", "muscle-gain"],
                        "sku": "BN-WP-CHOC-1KG",
                        "weight_grams": 1000
                    }
                },
                {
                    "summary": "Multivitamin Tablets",
                    "value": {
                        "name": "Daily Multivitamin (60 Tablets)",
                        "slug": "daily-multivitamin-60-tablets",
                        "description": "Complete daily multivitamin with 23 essential vitamins and minerals",
                        "price": 549.00,
                        "discount_price": None,
                        "category_id": None,
                        "images": [
                            "https://res.cloudinary.com/barenutr/image/upload/multivitamin.jpg"
                        ],
                        "nutritional_info": {
                            "serving_size": "1 tablet",
                            "vitamin_a_mcg": 900,
                            "vitamin_c_mg": 90,
                            "vitamin_d_iu": 1000,
                            "vitamin_b12_mcg": 2.4,
                            "zinc_mg": 11,
                            "iron_mg": 8
                        },
                        "tags": ["vitamins", "immunity", "daily-health"],
                        "sku": "BN-MV-60TAB",
                        "weight_grams": 60
                    }
                }
            ]
        }
    }


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[Decimal] = None
    discount_price: Optional[Decimal] = None
    images: Optional[List[str]] = None
    nutritional_info: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    is_active: Optional[bool] = None
    is_featured: Optional[bool] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "price": 379.00,
                "discount_price": 319.00,
                "is_featured": True,
                "tags": ["organic", "protein", "vegan", "bestseller"]
            }
        }
    }


class ProductResponse(ProductBase):
    id: UUID
    slug: str
    is_active: bool
    is_featured: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    items: List[ProductResponse]
    total: int
    page: int
    limit: int
    pages: int
