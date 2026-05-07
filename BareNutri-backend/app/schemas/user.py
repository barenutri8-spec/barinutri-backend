from pydantic import BaseModel, EmailStr, Field, model_validator
from typing import Optional
from uuid import UUID
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None


class UserRegister(UserBase):
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary": "Register with Email",
                    "value": {
                        "email": "john@barenutr.com",
                        "full_name": "John Doe",
                        "password": "John@1234",
                        "confirm_password": "John@1234"
                    }
                }
            ]
        }
    }

    @model_validator(mode="after")
    def validate_registration(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary": "Login with Email",
                    "value": {
                        "email": "john@barenutr.com",
                        "password": "John@1234"
                    }
                }
            ]
        }
    }


class EmailOTPVerify(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=4, max_length=8)

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "john@barenutr.com",
                "otp": "123456"
            }
        }
    }


class AuthMessageResponse(BaseModel):
    message: str
    expires_in: Optional[int] = None
    hint: Optional[str] = None
    next_step: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: Optional["UserResponse"] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }
    }


class UserResponse(BaseModel):
    id: UUID
    email: Optional[str] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    is_active: bool
    is_email_verified: bool
    is_phone_verified: bool
    profile_picture: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RegisterResponse(BaseModel):
    message: str
    user: UserResponse

    model_config = {
        "json_schema_extra": {
            "example": {
                "message": "Registration successful. Please login to receive OTP.",
                "user": {
                    "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "email": "john@barenutr.com",
                    "phone": None,
                    "full_name": "John Doe",
                    "role": "customer",
                    "is_active": True,
                    "is_email_verified": False,
                    "is_phone_verified": False,
                    "profile_picture": None,
                    "created_at": "2026-05-06T09:19:25.587611Z"
                }
            }
        }
    }


TokenResponse.model_rebuild()


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    profile_picture: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "full_name": "John Doe Updated",
                "profile_picture": "https://res.cloudinary.com/barenutr/image/upload/profile.jpg"
            }
        }
    }


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_new_password: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "current_password": "John@1234",
                "new_password": "NewPass@1234",
                "confirm_new_password": "NewPass@1234"
            }
        }
    }

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_new_password:
            raise ValueError("New passwords do not match")
        return self


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "john@barenutr.com"
            }
        }
    }


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=4, max_length=8)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_new_password: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "john@barenutr.com",
                "otp": "123456",
                "new_password": "NewPass@1234",
                "confirm_new_password": "NewPass@1234"
            }
        }
    }

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_new_password:
            raise ValueError("New passwords do not match")
        return self


class AssignRoleRequest(BaseModel):
    user_id: UUID
    role: str = Field(..., pattern="^(admin|customer|vendor)$")

    model_config = {
        "json_schema_extra": {
            "example": {
                "user_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "role": "vendor"
            }
        }
    }


class CreateAdminRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "admin@barenutr.com",
                "password": "Admin@1234",
                "full_name": "Super Admin"
            }
        }
    }


# ── Google OAuth ──────────────────────────────────────────────────────────────

class GoogleAuthorizationUrlRequest(BaseModel):
    """Request to get Google authorization URL"""
    redirect_uri: Optional[str] = None
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "redirect_uri": "http://localhost:3000/auth/callback/google"
            }
        }
    }


class GoogleAuthorizationUrlResponse(BaseModel):
    """Response containing Google authorization URL"""
    authorization_url: str
    state: str
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?client_id=...",
                "state": "random-state-token-for-csrf"
            }
        }
    }


class GoogleAuthCodeRequest(BaseModel):
    """Exchange authorization code for tokens"""
    code: str = Field(..., description="Authorization code from Google")
    state: str = Field(..., description="State token for CSRF verification")
    redirect_uri: Optional[str] = None
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "code": "4/0AX4XfWi...",
                "state": "random-state-token-for-csrf",
                "redirect_uri": "http://localhost:3000/auth/callback/google"
            }
        }
    }


class GoogleCallbackRequest(BaseModel):
    """Callback data with id_token for direct login"""
    id_token: str = Field(..., description="Google ID token (from oauth2-auto library)")
    access_token: Optional[str] = Field(None, description="Optional Google access token")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "id_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
                "access_token": "ya29.a0AfH6SMBx..."
            }
        }
    }
