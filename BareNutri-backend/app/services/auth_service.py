from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qs, unquote, urlparse

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.cache.cache_service import CacheService
from app.core.constants import CacheKey
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_otp,
    hash_password,
    verify_password,
)
from app.integrations.email import EmailClient
from app.repositories.user_repo import UserRepository
from app.schemas.user import (
    EmailOTPRequest,
    EmailOTPVerify,
    RegisterResponse,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.utils.logger import logger


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.cache = CacheService()

    async def register(self, data: UserRegister) -> RegisterResponse:
        if await self.user_repo.get_by_email(data.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        user = await self.user_repo.create(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
        )
        logger.info(f"New user registered: {user.id}")
        return RegisterResponse(
            message="Registration successful. Please login to receive OTP.",
            user=UserResponse.model_validate(user),
        )

    async def login_send_otp(self, data: UserLogin) -> dict:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not user.hashed_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This account does not have a password. Use Google OAuth or contact support.",
            )

        if not verify_password(data.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        return await self.request_email_otp(EmailOTPRequest(email=data.email))

    async def request_email_otp(self, data: EmailOTPRequest) -> dict:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not registered")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        otp = generate_otp()
        cache_key = self._email_otp_cache_key(data.email)
        ttl = settings.OTP_EXPIRE_MINUTES * 60
        stored = await self.cache.set(
            cache_key,
            otp,
            ttl=ttl,
        )
        if not stored:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP service unavailable. Redis is not connected.",
            )

        email_client = EmailClient()
        email_sent = await email_client.send_otp_email(data.email, otp)

        if not email_sent:
            await self.cache.delete(cache_key)
            logger.warning(f"Failed to send OTP email to {data.email}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to send OTP email. Check SMTP configuration.",
            )

        logger.info(f"OTP sent to email {data.email}")

        return {
            "message": "OTP sent successfully to your email",
            "expires_in": ttl,
            "hint": otp if settings.DEBUG else None,
        }

    async def verify_email_otp(self, data: EmailOTPVerify) -> TokenResponse:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        cache_key = self._email_otp_cache_key(data.email)
        cached_otp = await self.cache.get(cache_key)

        if not cached_otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired or not requested. Please request a new OTP.",
            )

        if str(cached_otp) != data.otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

        await self.cache.delete(cache_key)
        await self.user_repo.update(
            user,
            is_email_verified=True,
        )

        logger.info(f"User verified via email OTP: {user.id}")
        return await self._issue_tokens(user)

    def _email_otp_cache_key(self, email: str) -> str:
        return f"{CacheKey.OTP}email:{email.lower()}"

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        rt = await self.user_repo.get_refresh_token(refresh_token)
        if not rt:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token. Please login again.",
            )
        await self.user_repo.revoke_refresh_token(refresh_token)
        return await self._issue_tokens(rt.user)

    async def logout(self, refresh_token: str) -> None:
        await self.user_repo.revoke_refresh_token(refresh_token)

    async def google_login_with_code(self, code: str, redirect_uri: Optional[str] = None) -> TokenResponse:
        from app.integrations.google_oauth import get_google_oauth_client

        client = get_google_oauth_client()
        auth_code = self._extract_google_auth_code(code)
        token_response = await client.exchange_code_for_token(auth_code, redirect_uri=redirect_uri)
        user_info = await client.get_user_info(token_response.access_token)

        return await self._login_google_user(
            google_id=user_info.id,
            email=user_info.email,
            name=user_info.name,
            picture=user_info.picture,
            verified_email=user_info.verified_email,
            log_label="authorization code",
        )

    def _extract_google_auth_code(self, code: str) -> str:
        code = unquote(code.strip())

        if code.startswith("eyJ"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Received a Google ID token, not an authorization code. "
                    "Send this value to /auth/google/token or use Google auth-code flow."
                ),
            )

        if code.startswith("ya29."):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Received a Google access token, not an authorization code. "
                    "Use /auth/google/token for token login."
                ),
            )

        if code.startswith("http://") or code.startswith("https://"):
            query_code = parse_qs(urlparse(code).query).get("code")
            if query_code:
                return query_code[0]

        if "code=" in code:
            query_code = parse_qs(code.lstrip("?")).get("code")
            if query_code:
                return query_code[0]

        if len(code) < 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google authorization code looks too short or malformed.",
            )

        return code

    async def google_login_with_token(self, id_token: str, access_token: str) -> TokenResponse:
        from app.integrations.google_oauth import get_google_oauth_client

        client = get_google_oauth_client()
        user_info = await client.get_user_info(access_token)

        return await self._login_google_user(
            google_id=user_info.id,
            email=user_info.email,
            name=user_info.name,
            picture=user_info.picture,
            verified_email=user_info.verified_email,
            log_label="token",
        )

    async def _login_google_user(
        self,
        *,
        google_id: str,
        email: str,
        name: str | None,
        picture: str | None,
        verified_email: bool,
        log_label: str,
    ) -> TokenResponse:
        if not verified_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google email is not verified",
            )

        user = await self.user_repo.get_by_email(email)
        if user:
            if user.google_id and user.google_id != google_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This email is registered with a different Google account.",
                )
            if not user.google_id:
                await self.user_repo.update(
                    user,
                    google_id=google_id,
                    oauth_provider="google",
                    is_email_verified=True,
                )
        else:
            user = await self.user_repo.create(
                email=email,
                full_name=name,
                profile_picture=picture,
                google_id=google_id,
                oauth_provider="google",
                is_email_verified=True,
            )
            logger.info(f"New user created via Google OAuth: {user.id}")

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        logger.info(f"User logged in via Google OAuth {log_label}: {user.id}")
        return await self._issue_tokens(user)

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
