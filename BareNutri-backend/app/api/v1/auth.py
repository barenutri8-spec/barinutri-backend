from fastapi import APIRouter, Depends, status, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.auth_service import AuthService
from app.schemas.user import (
    UserRegister,
    UserLogin,
    PhoneOTPRequest,
    PhoneOTPVerify,
    EmailOTPRequest,
    EmailOTPVerify,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    UserUpdate,
    ChangePasswordRequest,
    SetPasswordRequest,
    AssignRoleRequest,
    CreateAdminRequest,
)
from app.core.dependencies import get_current_user, get_current_admin
from app.core.security import hash_password, verify_password
from app.core.constants import UserRole
from app.config import settings
from app.repositories.user_repo import UserRepository
from fastapi import HTTPException

router = APIRouter()


# ── Register ──────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="""
Register with:
- **Email + Password** → can login via email/password
- **Phone only** → can login via OTP
- **Phone + Password** → can login via both
""",
)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.register(data)


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login with email or phone + password",
    description="Pass either `email` or `phone` (not both) along with `password`.",
)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.login_with_password(data)


# ── OTP ───────────────────────────────────────────────────────────────────────

@router.post(
    "/otp/request",
    summary="Request OTP for phone login",
    description="Sends a 6-digit OTP to the registered phone number. Requires Redis.",
)
async def request_otp(data: PhoneOTPRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.request_phone_otp(data)


@router.post(
    "/otp/verify",
    response_model=TokenResponse,
    summary="Verify OTP and login",
    description="Verify the OTP received on phone. Returns JWT tokens on success.",
)
async def verify_otp(data: PhoneOTPVerify, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.verify_phone_otp(data)


# ── Email OTP ─────────────────────────────────────────────────────────────────

@router.post(
    "/email/otp/request",
    summary="Request OTP for email login",
    description="Sends a 6-digit OTP to the registered email address. Requires Redis and email configuration.",
)
async def request_email_otp(data: EmailOTPRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.request_email_otp(data)


@router.post(
    "/email/otp/verify",
    response_model=TokenResponse,
    summary="Verify email OTP and login",
    description="Verify the OTP received on email. Returns JWT tokens on success.",
)
async def verify_email_otp(data: EmailOTPVerify, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.verify_email_otp(data)


# ── Token Management ──────────────────────────────────────────────────────────

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchange a valid refresh token for a new access + refresh token pair.",
)
async def refresh_token(data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.refresh_tokens(data.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Logout",
    description="Revokes the refresh token. The access token will expire naturally.",
)
async def logout(data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    await service.logout(data.refresh_token)


# ── Current User ──────────────────────────────────────────────────────────────

@router.get("/me", response_model=UserResponse, summary="Get my profile")
async def get_me(current_user=Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse, summary="Update my profile")
async def update_me(
    data: UserUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = UserRepository(db)
    return await repo.update(current_user, **data.model_dump(exclude_unset=True))


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change password",
    description="For users who already have a password set.",
)
async def change_password(
    data: ChangePasswordRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No password set. Use POST /me/set-password to create one.",
        )
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    repo = UserRepository(db)
    await repo.update(current_user, hashed_password=hash_password(data.new_password))


@router.post(
    "/me/set-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Set password (phone-only users)",
    description="For users who registered with phone only and want to add a password.",
)
async def set_password(
    data: SetPasswordRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password already set. Use PUT /me/password to change it.",
        )
    repo = UserRepository(db)
    await repo.update(current_user, hashed_password=hash_password(data.new_password))


# ── Admin ─────────────────────────────────────────────────────────────────────

@router.post(
    "/admin/create",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Bootstrap first admin (no login required)",
    description="""
Create the first admin user without needing an existing admin.

Send the `ADMIN_SECRET_KEY` from your `.env` file in the `X-Admin-Secret` header.
""",
)
async def create_admin(
    data: CreateAdminRequest,
    db: AsyncSession = Depends(get_db),
    x_admin_secret: str = Header(..., description="Value of ADMIN_SECRET_KEY from .env"),
):
    if x_admin_secret != settings.ADMIN_SECRET_KEY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid admin secret")

    repo = UserRepository(db)
    if await repo.get_by_email(data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    return await repo.create(
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=UserRole.ADMIN,
        is_email_verified=True,
    )


@router.put(
    "/admin/assign-role",
    response_model=UserResponse,
    summary="Assign role to a user (admin only)",
)
async def assign_role(
    data: AssignRoleRequest,
    db: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
):
    repo = UserRepository(db)
    user = await repo.get_by_id(data.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return await repo.update(user, role=data.role)


@router.get(
    "/admin/users",
    response_model=list[UserResponse],
    summary="List all users (admin only)",
)
async def list_users(
    db: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
):
    from sqlalchemy import select
    from app.models.user import User
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return result.scalars().all()
