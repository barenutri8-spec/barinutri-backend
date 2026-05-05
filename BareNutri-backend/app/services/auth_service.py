from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    generate_otp,
)
from app.core.constants import CacheTTL, CacheKey
from app.config import settings
from app.repositories.user_repo import UserRepository
from app.schemas.user import (
    UserRegister,
    UserLogin,
    PhoneOTPRequest,
    PhoneOTPVerify,
    EmailOTPRequest,
    EmailOTPVerify,
    TokenResponse,
    UserResponse,
)
from app.cache.cache_service import CacheService
from app.integrations.email import EmailClient
from app.cache.redis_client import get_redis
from app.utils.logger import logger


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.cache = CacheService()

    # ── Register ──────────────────────────────────────────────────────────

    async def register(self, data: UserRegister) -> TokenResponse:
        if data.email:
            if await self.user_repo.get_by_email(data.email):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        if data.phone:
            if await self.user_repo.get_by_phone(data.phone):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone number already registered")

        user = await self.user_repo.create(
            email=data.email,
            phone=data.phone,
            full_name=data.full_name,
            hashed_password=hash_password(data.password) if data.password else None,
        )
        logger.info(f"New user registered: {user.id}")
        return await self._issue_tokens(user)

    # ── Login with email or phone + password ──────────────────────────────

    async def login_with_password(self, data: UserLogin) -> TokenResponse:
        # Fetch user by email or phone
        if data.email:
            user = await self.user_repo.get_by_email(data.email)
        else:
            user = await self.user_repo.get_by_phone(data.phone)

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not user.hashed_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This account uses OTP login. Use POST /auth/otp/request instead.",
            )

        if not verify_password(data.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        logger.info(f"User logged in via password: {user.id}")
        return await self._issue_tokens(user)

    # ── OTP: Request ──────────────────────────────────────────────────────

    async def request_phone_otp(self, data: PhoneOTPRequest) -> dict:
        # Check Redis is available before proceeding
        redis = await get_redis()
        if not redis:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP service unavailable. Redis is not connected.",
            )

        user = await self.user_repo.get_by_phone(data.phone)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Phone number not registered")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        otp = generate_otp()
        cache_key = f"{CacheKey.OTP}{data.phone}"
        stored = await self.cache.set(cache_key, otp, ttl=CacheTTL.OTP)

        if not stored:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to store OTP. Try again.",
            )

        # TODO: Send OTP via SMS provider (Twilio / MSG91)
        logger.info(f"OTP for {data.phone}: {otp}")  # Remove in production

        return {
            "message": "OTP sent successfully",
            "expires_in": CacheTTL.OTP,
            "hint": otp if settings.DEBUG else None,  # Show OTP only in DEBUG mode
        }

    # ── OTP: Verify ───────────────────────────────────────────────────────

    async def verify_phone_otp(self, data: PhoneOTPVerify) -> TokenResponse:
        redis = await get_redis()
        if not redis:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP service unavailable. Redis is not connected.",
            )

        cache_key = f"{CacheKey.OTP}{data.phone}"
        stored_otp = await self.cache.get(cache_key)

        if not stored_otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired or not requested. Please request a new OTP.",
            )

        if stored_otp != data.otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

        await self.cache.delete(cache_key)

        user = await self.user_repo.get_by_phone(data.phone)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if not user.is_phone_verified:
            await self.user_repo.update(user, is_phone_verified=True)

        logger.info(f"User verified via OTP: {user.id}")
        return await self._issue_tokens(user)

    # ── Email OTP: Request ────────────────────────────────────────────────

    async def request_email_otp(self, data: EmailOTPRequest) -> dict:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not registered")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        otp = generate_otp()
        now = datetime.now(timezone.utc)
        
        # Store OTP in database
        await self.user_repo.update(
            user,
            email_otp_code=otp,
            email_otp_requested_at=now
        )

        # Send OTP via email
        email_client = EmailClient()
        email_sent = await email_client.send_otp_email(data.email, otp)
        
        if not email_sent:
            logger.warning(f"Failed to send OTP email to {data.email}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to send OTP email. Check SMTP configuration.",
            )

        logger.info(f"OTP sent to email {data.email}")

        return {
            "message": "OTP sent successfully to your email",
            "expires_in": settings.OTP_EXPIRE_MINUTES * 60,
            "hint": otp if settings.DEBUG else None,  # Show OTP only in DEBUG mode
        }

    # ── Email OTP: Verify ────────────────────────────────────────────────

    async def verify_email_otp(self, data: EmailOTPVerify) -> TokenResponse:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if not user.email_otp_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP not requested. Please request a new OTP.",
            )

        if user.email_otp_code != data.otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

        # Check OTP expiration
        now = datetime.now(timezone.utc)
        otp_age = (now - user.email_otp_requested_at).total_seconds() / 60
        if otp_age > settings.OTP_EXPIRE_MINUTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired. Please request a new OTP.",
            )

        # Clear OTP and mark email as verified
        await self.user_repo.update(
            user,
            email_otp_code=None,
            email_otp_requested_at=None,
            is_email_verified=True
        )

        logger.info(f"User verified via email OTP: {user.id}")
        return await self._issue_tokens(user)

    # ── Refresh Token ─────────────────────────────────────────────────────

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        rt = await self.user_repo.get_refresh_token(refresh_token)
        if not rt:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token. Please login again.",
            )
        await self.user_repo.revoke_refresh_token(refresh_token)
        return await self._issue_tokens(rt.user)

    # ── Logout ────────────────────────────────────────────────────────────

    async def logout(self, refresh_token: str) -> None:
        await self.user_repo.revoke_refresh_token(refresh_token)

    # ── Internal ──────────────────────────────────────────────────────────

    async def _issue_tokens(self, user) -> TokenResponse:
        access_token = create_access_token(
            subject=str(user.id),
            extra_data={"role": user.role, "email": user.email},
        )
        refresh_token = create_refresh_token(subject=str(user.id))
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        await self.user_repo.save_refresh_token(user.id, refresh_token, expires_at)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )
