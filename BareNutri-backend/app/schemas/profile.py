"""Schemas for user profile"""
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr
from datetime import datetime


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = None


class UserProfileResponse(BaseModel):
    id: UUID
    email: str
    phone: Optional[str]
    full_name: Optional[str]
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    zip_code: Optional[str]
    country: Optional[str]
    is_email_verified: bool
    is_phone_verified: bool
    profile_picture: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
