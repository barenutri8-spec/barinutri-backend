from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from typing import Optional, Tuple, List
from uuid import UUID
from datetime import datetime, timezone

from app.models.user import User, RefreshToken
from app.core.constants import UserRole


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: str | UUID) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_phone(self, phone: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.phone == phone))
        return result.scalar_one_or_none()

    async def create(self, **kwargs) -> User:
        user = User(**kwargs)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update(self, user: User, **kwargs) -> User:
        for key, value in kwargs.items():
            setattr(user, key, value)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def save_refresh_token(self, user_id: UUID, token: str, expires_at: datetime) -> RefreshToken:
        rt = RefreshToken(user_id=user_id, token=token, expires_at=expires_at)
        self.db.add(rt)
        await self.db.flush()
        return rt

    async def get_refresh_token(self, token: str) -> Optional[RefreshToken]:
        result = await self.db.execute(
            select(RefreshToken).where(
                and_(
                    RefreshToken.token == token,
                    RefreshToken.revoked == False,
                    RefreshToken.expires_at > datetime.now(timezone.utc),
                )
            ).options(selectinload(RefreshToken.user))
        )
        return result.scalar_one_or_none()

    async def revoke_refresh_token(self, token: str) -> None:
        rt = await self.db.execute(select(RefreshToken).where(RefreshToken.token == token))
        rt = rt.scalar_one_or_none()
        if rt:
            rt.revoked = True
            await self.db.flush()

    async def revoke_all_user_tokens(self, user_id: UUID) -> None:
        result = await self.db.execute(
            select(RefreshToken).where(
                and_(RefreshToken.user_id == user_id, RefreshToken.revoked == False)
            )
        )
        tokens = result.scalars().all()
        for token in tokens:
            token.revoked = True
        await self.db.flush()

    async def get_all_customers(
        self,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
    ) -> Tuple[List[User], int]:
        """Get all customers with optional search filter"""
        filters = [User.role == UserRole.CUSTOMER]
        
        if search:
            filters.append(
                or_(
                    User.email.ilike(f"%{search}%"),
                    User.full_name.ilike(f"%{search}%"),
                    User.phone.ilike(f"%{search}%"),
                )
            )
        
        # Get total count
        count_stmt = select(func.count(User.id)).where(and_(*filters))
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar() or 0
        
        # Get paginated results
        stmt = select(User).where(and_(*filters)).offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        customers = result.scalars().all()
        
        return customers, total
