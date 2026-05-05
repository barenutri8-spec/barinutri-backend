from pydantic import BaseModel, EmailStr, Field, model_validator
from typing import Optional
from uuid import UUID
from datetime import datetime
import re

PHONE_PATTERN = r"^\+?[1-9]\d{9,14}$"


class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None


class UserRegister(UserBase):
    password: Optional[str] = Field(None, min_length=8, max_length=128)
    confirm_password: Optional[str] = None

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
                },
                {
                    "summary": "Register with Phone (OTP login)",
                    "value": {
                        "phone": "+919876543210",
                        "full_name": "John Doe"
                    }
                },
                {
                    "summary": "Register with Phone + Password",
                    "value": {
                        "phone": "+919876543210",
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
        if not self.email and not self.phone:
            raise ValueError("Either email or phone is required")
        if self.email and not self.password:
            raise ValueError("Password is required for email registration")
        if self.password and self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if self.phone and not re.match(PHONE_PATTERN, self.phone):
            raise ValueError("Invalid phone number. Use E.164 format e.g. +919999999999")
        return self


class UserLogin(BaseModel):
    email: Optional[EmailStr] = Field(None, description="Use email OR phone, not both")
    phone: Optional[str] = None
    password: str

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "summary": "Login with Email",
                    "value": {
                        "email": "john@barenutr.com",
                        "password": "John@1234"
                    }
                },
                {
                    "summary": "Login with Phone",
                    "value": {
                        "phone": "+919876543210",
                        "password": "John@1234"
                    }
                }
            ]
        }
    }

    @model_validator(mode="after")
    def validate_login(self):
        if not self.email and not self.phone:
            raise ValueError("Either email or phone is required")
        if self.email and self.phone:
            raise ValueError("Provide either email or phone, not both")
        if self.phone and not re.match(PHONE_PATTERN, self.phone):
            raise ValueError("Invalid phone number format")
        return self


class PhoneOTPRequest(BaseModel):
    phone: str = Field(..., description="E.164 format e.g. +919999999999")

    model_config = {
        "json_schema_extra": {
            "example": {
                "phone": "+919876543210"
            }
        }
    }

    @model_validator(mode="after")
    def validate_phone(self):
        if not re.match(PHONE_PATTERN, self.phone):
            raise ValueError("Invalid phone number. Use E.164 format e.g. +919999999999")
        return self


class PhoneOTPVerify(BaseModel):
    phone: str
    otp: str = Field(..., min_length=4, max_length=8)

    model_config = {
        "json_schema_extra": {
            "example": {
                "phone": "+919876543210",
                "otp": "123456"
            }
        }
    }


class EmailOTPRequest(BaseModel):
    email: EmailStr = Field(..., description="Email address for OTP")

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "john@barenutr.com"
            }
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


class SetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_new_password: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "new_password": "NewPass@1234",
                "confirm_new_password": "NewPass@1234"
            }
        }
    }

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_new_password:
            raise ValueError("Passwords do not match")
        return self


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
