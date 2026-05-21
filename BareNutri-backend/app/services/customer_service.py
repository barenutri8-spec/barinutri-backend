"""Customer management service"""
from typing import Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from app.repositories.user_repo import UserRepository
from app.models.user import User
from app.utils.logger import logger


class CustomerService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)

    async def get_customer_details(self, user_id: UUID) -> Optional[User]:
        """Get customer details by ID"""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found"
            )
        return user

    async def get_all_customers(
        self,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
    ) -> tuple[List[User], int]:
        """Get all customers with optional search filter"""
        customers, total = await self.user_repo.get_all_customers(
            skip=skip,
            limit=limit,
            search=search,
        )
        return customers, total

    async def toggle_user_active_status(
        self,
        user_id: UUID,
        is_active: bool,
    ) -> User:
        """Activate or deactivate a user"""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        user.is_active = is_active
        self.db.add(user)
        await self.db.flush()

        status_text = "activated" if is_active else "deactivated"
        logger.info(f"User {user_id} {status_text}")

        return user

    async def update_user_profile(
        self,
        user_id: UUID,
        full_name: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        address: Optional[str] = None,
        city: Optional[str] = None,
        state: Optional[str] = None,
        zip_code: Optional[str] = None,
        country: Optional[str] = None,
    ) -> User:
        """Update user profile (customer or admin)"""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Check if email is being changed and if new email already exists
        if email and email != user.email:
            existing = await self.user_repo.get_by_email(email)
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already in use"
                )
            user.email = email

        # Check if phone is being changed and if new phone already exists
        if phone and phone != user.phone:
            existing = await self.user_repo.get_by_phone(phone)
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Phone already in use"
                )
            user.phone = phone

        # Update all provided fields
        if full_name:
            user.full_name = full_name
        if address:
            user.address = address
        if city:
            user.city = city
        if state:
            user.state = state
        if zip_code:
            user.zip_code = zip_code
        if country:
            user.country = country

        self.db.add(user)
        await self.db.flush()

        logger.info(f"User profile updated: {user_id}")
        return user
