from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: Optional[str] = Field(None, max_length=150)
    institution_or_group: Optional[str] = Field(None, max_length=150)


class UserLoginRequest(BaseModel):
    login: str = Field(..., description="Username або email користувача")
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenVerifyResponse(BaseModel):
    valid: bool
    user_id: UUID
    jti: UUID
    roles: List[str]


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    profile_id: UUID
    full_name: Optional[str] = None
    institution_or_group: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, max_length=150)
    institution_or_group: Optional[str] = Field(None, max_length=150)
    avatar_url: Optional[str] = Field(None, max_length=500)
    bio: Optional[str] = Field(None, max_length=1000)


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role_id: UUID
    name: str
    description: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    username: str
    email: EmailStr
    is_active: bool
    created_at: datetime
    profile: Optional[ProfileResponse] = None
    roles: List[str] = []


class UserPublicResponse(BaseModel):
    user_id: UUID
    username: str
    full_name: Optional[str] = None
    institution_or_group: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None