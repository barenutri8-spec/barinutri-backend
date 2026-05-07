from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qs, unquote, urlparse

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.cache.cache_service import CacheService
from app.core.constants import CacheKey, UserRole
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
    EmailOTPVerify,
    ForgotPasswordRequest,
    ResetPasswordRequest,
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

    async def register(self, data: UserRegister) -> dict:
        if await self.user_repo.get_by_email(data.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        return await self._send_otp(
            email=data.email,
            cache_key=self._registration_cache_key(data.email),
            cache_value={
                "email": str(data.email),
                "full_name": data.full_name,
                "password": data.password,
            },
            success_message="OTP sent successfully. Verify it to create your account.",
        )

    async def verify_registration_otp(self, data: EmailOTPVerify) -> TokenResponse:
        if await self.user_repo.get_by_email(data.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        cache_key = self._registration_cache_key(data.email)
        pending = await self.cache.get(cache_key)
        if not pending:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired or registration was not started. Please register again.",
            )
        if str(pending.get("otp")) != data.otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

        user = await self.user_repo.create(
            email=pending["email"],
            full_name=pending.get("full_name"),
            hashed_password=hash_password(pending["password"]),
            is_email_verified=True,
        )
        await self.cache.delete(cache_key)

        logger.info(f"New user registered after OTP verification: {user.id}")
        return await self._issue_tokens(user)

    async def login(self, data: UserLogin) -> TokenResponse | dict:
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

        if user.role == UserRole.ADMIN:
            response = await self._send_otp(
                email=data.email,
                cache_key=self._admin_login_cache_key(data.email),
                cache_value={"user_id": str(user.id)},
                success_message="Admin OTP sent successfully. Verify it to complete login.",
            )
            response["next_step"] = "admin_otp"
            logger.info(f"Admin password verified; OTP sent: {user.id}")
            return response

        logger.info(f"User logged in with password: {user.id}")
        return await self._issue_tokens(user)

    async def verify_admin_login_otp(self, data: EmailOTPVerify) -> TokenResponse:
        cache_key = self._admin_login_cache_key(data.email)
        cached = await self.cache.get(cache_key)
        if not cached:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="OTP expired or admin login was not started. Access denied.",
            )

        if str(cached.get("otp")) != data.otp:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid OTP. Access denied.")

        user = await self.user_repo.get_by_id(cached.get("user_id"))
        if not user or user.role != UserRole.ADMIN:
            await self.cache.delete(cache_key)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access denied")

        if not user.is_active:
            await self.cache.delete(cache_key)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin account is inactive")

        await self.cache.delete(cache_key)
        logger.info(f"Admin logged in after OTP verification: {user.id}")
        return await self._issue_tokens(user)

    async def request_password_reset_otp(self, data: ForgotPasswordRequest) -> dict:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not registered")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")
        if not user.hashed_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This account does not have a password. Use Google OAuth or contact support.",
            )

        return await self._send_otp(
            email=data.email,
            cache_key=self._forgot_password_cache_key(data.email),
            cache_value={},
            success_message="Password reset OTP sent successfully to your email",
        )

    async def reset_password(self, data: ResetPasswordRequest) -> TokenResponse:
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        cache_key = self._forgot_password_cache_key(data.email)
        cached = await self.cache.get(cache_key)
        if not cached:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired or not requested. Please request a new OTP.",
            )
        if str(cached.get("otp")) != data.otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

        await self.user_repo.update(user, hashed_password=hash_password(data.new_password))
        await self.user_repo.revoke_all_user_tokens(user.id)
        await self.cache.delete(cache_key)

        logger.info(f"Password reset completed: {user.id}")
        return await self._issue_tokens(user)

    async def _send_otp(
        self,
        *,
        email: str,
        cache_key: str,
        cache_value: dict,
        success_message: str,
    ) -> dict:
        otp = generate_otp()
        ttl = settings.OTP_EXPIRE_MINUTES * 60
        payload = {**cache_value, "otp": otp}
        stored = await self.cache.set(
            cache_key,
            payload,
            ttl=ttl,
        )
        if not stored:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP service unavailable. Redis is not connected.",
        )

        email_client = EmailClient()
        email_sent = await email_client.send_otp_email(email, otp)

        if not email_sent:
            await self.cache.delete(cache_key)
            logger.warning(f"Failed to send OTP email to {email}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to send OTP email. Check SMTP configuration.",
            )

        logger.info(f"OTP sent to email {email}")

        return {
            "message": success_message,
            "expires_in": ttl,
            "hint": otp if settings.DEBUG else None,
        }

    def _registration_cache_key(self, email: str) -> str:
        return f"{CacheKey.OTP}register:{email.lower()}"

    def _forgot_password_cache_key(self, email: str) -> str:
        return f"{CacheKey.OTP}forgot-password:{email.lower()}"

    def _admin_login_cache_key(self, email: str) -> str:
        return f"{CacheKey.OTP}admin-login:{email.lower()}"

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

    async def google_login_with_token(self, id_token: str, access_token: Optional[str] = None) -> TokenResponse:
        from app.integrations.google_oauth import get_google_oauth_client

        client = get_google_oauth_client()
        claims = await client.verify_and_decode_id_token(id_token)

        return await self._login_google_user(
            google_id=claims["sub"],
            email=claims["email"],
            name=claims.get("name"),
            picture=claims.get("picture"),
            verified_email=True,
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
