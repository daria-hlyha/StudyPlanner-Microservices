from datetime import datetime
from typing import List, Literal, Optional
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



class UserRoleAssignRequest(BaseModel):
    role_name: Literal["owner", "viewer", "commenter"] = Field(
        ..., description="Назва ролі: owner, viewer або commenter"
    )


class UserRolesResponse(BaseModel):
    user_id: UUID
    username: str
    roles: List[RoleResponse]


class ResourceAccessGrantRequest(BaseModel):
    resource_id: UUID = Field(..., description="UUID навчального плану або розкладу")
    resource_type: str = Field(default="study_plan", max_length=50)
    target_user_id: UUID = Field(..., description="UUID користувача, якому надається доступ")
    role_name: Literal["viewer", "commenter"] = Field(
        ..., description="Рівень доступу: viewer (спостерігач) або commenter (коментатор)"
    )


class ResourceAccessUpdateRequest(BaseModel):
    role_name: Literal["viewer", "commenter"] = Field(
        ..., description="Новий рівень доступу: viewer або commenter"
    )


class ResourceAccessResponse(BaseModel):
    access_id: UUID
    resource_id: UUID
    resource_type: str
    owner_id: UUID
    user_id: UUID
    username: str
    full_name: Optional[str] = None
    role: str
    granted_at: datetime


class AccessCheckResponse(BaseModel):
    has_access: bool
    resource_id: UUID
    user_id: UUID
    role: Optional[str] = None  # owner, viewer, commenter або None
    can_view: bool
    can_comment: bool
    can_edit: bool