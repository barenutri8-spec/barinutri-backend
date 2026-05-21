import secrets
from typing import Union

from fastapi import APIRouter, Depends, status, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.integrations.google_oauth import get_google_oauth_client
from app.services.auth_service import AuthService
from app.schemas.user import (
    UserRegister,
    UserLogin,
    EmailOTPVerify,
    AuthMessageResponse,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    UserUpdate,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    AssignRoleRequest,
    CreateAdminRequest,
    GoogleAuthorizationUrlRequest,
    GoogleAuthorizationUrlResponse,
    GoogleAuthCodeRequest,
    GoogleCallbackRequest,
)
from app.core.dependencies import get_current_user, get_current_admin
from app.core.security import hash_password, verify_password
from app.core.constants import UserRole
from app.core.rate_limit import limiter, RateLimitConfig
from app.config import settings
from app.repositories.user_repo import UserRepository
from fastapi import HTTPException

router = APIRouter()


# ── Register ──────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=AuthMessageResponse,
    summary="Register a new user",
    description="Start email/password registration by sending an OTP. Verify OTP to create the account and receive JWT tokens.",
)
@limiter.limit(RateLimitConfig.AUTH_REGISTER)
async def register(request: Request, data: UserRegister, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.register(data)


@router.post(
    "/register/verify-otp",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Verify registration OTP",
    description="Verify the registration OTP, hash the password, create the user, and return JWT tokens.",
)
@limiter.limit(RateLimitConfig.AUTH_REGISTER)
async def verify_register_otp(request: Request, data: EmailOTPVerify, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.verify_registration_otp(data)


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post(
    "/login",
    response_model=Union[TokenResponse, AuthMessageResponse],
    summary="Login with email and password",
    description="Return JWT tokens for users. For admins, compare bcrypt password and send OTP/MFA instead.",
)
@limiter.limit(RateLimitConfig.AUTH_LOGIN)
async def login(request: Request, data: UserLogin, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.login(data)


# ── Email OTP Verification ────────────────────────────────────────────────────

@router.post(
    "/forgot-password",
    response_model=AuthMessageResponse,
    summary="Send forgot-password OTP",
    description="Send an OTP to the account email before accepting a new password.",
)
@limiter.limit(RateLimitConfig.AUTH_LOGIN)
async def forgot_password(request: Request, data: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.request_password_reset_otp(data)


@router.post(
    "/forgot-password/reset",
    response_model=TokenResponse,
    summary="Reset password with OTP",
    description="Verify OTP, hash the new password, update the user, revoke old refresh tokens, and return JWT tokens.",
)
@limiter.limit(RateLimitConfig.AUTH_REFRESH)
async def reset_password(request: Request, data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.reset_password(data)


# ── Token Management ──────────────────────────────────────────────────────────

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchange a valid refresh token for a new access + refresh token pair.",
)
@limiter.limit(RateLimitConfig.AUTH_REFRESH)
async def refresh_token(request: Request, data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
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
            detail="No password set.",
        )
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    repo = UserRepository(db)
    await repo.update(current_user, hashed_password=hash_password(data.new_password))


# ── Admin ─────────────────────────────────────────────────────────────────────

@router.post(
    "/admin/login/verify-otp",
    response_model=TokenResponse,
    summary="Verify admin login OTP",
    description="Verify admin OTP/MFA and return JWT tokens on success.",
)
async def verify_admin_login_otp(data: EmailOTPVerify, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.verify_admin_login_otp(data)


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


# ── Google OAuth ──────────────────────────────────────────────────────────────

@router.post(
    "/google/authorization-url",
    response_model=GoogleAuthorizationUrlResponse,
    summary="Get Google authorization URL",
    description="""
Get the URL to redirect user to Google login page.

**Flow:**
1. Call this endpoint to get authorization URL
2. Redirect user to the returned URL
3. User logs in with Google
4. Google redirects user back with `code` parameter
5. Exchange code via POST /auth/google/callback
""",
)
async def get_google_auth_url(data: GoogleAuthorizationUrlRequest = None):
    """Generate Google OAuth authorization URL with CSRF token"""
    client = get_google_oauth_client()
    state = secrets.token_urlsafe(32)  # CSRF token
    redirect_uri = data.redirect_uri if data else None
    authorization_url = client.get_authorization_url(state, redirect_uri=redirect_uri)
    
    return GoogleAuthorizationUrlResponse(
        authorization_url=authorization_url,
        state=state,
    )


@router.post(
    "/google/callback",
    response_model=TokenResponse,
    summary="Login with Google authorization code",
    description="""
Exchange Google authorization code for JWT tokens.

**Called after user confirms login in Google consent screen.**

The frontend receives a `code` parameter in the redirect URL.
Send this code along with the `state` to get your app's JWT tokens.

**Example Flow:**
1. User clicks "Login with Google"
2. Redirected to Google login page (from GET /auth/google/authorization-url)
3. User authenticates and consents
4. Google redirects to: `http://localhost:3000/auth/callback?code=XXX&state=YYY`
5. Frontend calls this endpoint with `code` and `state`
6. Returns access/refresh tokens
""",
)
async def google_callback(data: GoogleAuthCodeRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.google_login_with_code(data.code, redirect_uri=data.redirect_uri)


@router.post(
    "/google/token",
    response_model=TokenResponse,
    summary="Login with Google ID token (direct)",
    description="""
Direct login using Google tokens from frontend oauth2-auto library.

**Modern Frontend Flow (Recommended):**

Use the `@react-oauth/google` or `@react-oauth/google` library on frontend:

```javascript
import { GoogleLogin } from '@react-oauth/google';

<GoogleLogin
  onSuccess={credentialResponse => {
    // Send idToken to backend
    fetch('/auth/google/token', {
      method: 'POST',
      body: JSON.stringify({
        id_token: credentialResponse.credential,
        access_token: credentialResponse.access_token
      })
    })
  }}
/>
```

**This endpoint:**
1. Verifies the token was issued by Google
2. Fetches user info from Google
3. Creates or updates user in database
4. Returns JWT tokens for your app
5. No page redirect needed - instant login

**Advantages:**
- Faster than authorization code flow
- No server redirect needed
- Better UX with instant login
""",
)
async def google_token_login(data: GoogleCallbackRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.google_login_with_token(data.id_token, data.access_token)
