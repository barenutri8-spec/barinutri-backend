"""User profile endpoints"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.dependencies import get_current_user
from app.services.customer_service import CustomerService
from app.schemas.profile import UserProfileResponse, UserProfileUpdateRequest
from app.models.user import User

router = APIRouter(prefix="/profile")


@router.get("", response_model=UserProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
):
    """Get current user's profile"""
    return UserProfileResponse.from_orm(current_user)


@router.put("", response_model=UserProfileResponse)
async def update_profile(
    request: UserProfileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update current user's profile"""
    customer_service = CustomerService(db)
    updated_user = await customer_service.update_user_profile(
        user_id=current_user.id,
        full_name=request.full_name,
        phone=request.phone,
        email=request.email,
        address=request.address,
        city=request.city,
        state=request.state,
        zip_code=request.zip_code,
        country=request.country,
    )
    await db.commit()
    return UserProfileResponse.from_orm(updated_user)
