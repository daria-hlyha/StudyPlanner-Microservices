import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "auth"}

    user_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile = relationship("Profile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    roles = relationship("Role", secondary="auth.user_roles", back_populates="users")


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = {"schema": "auth"}

    profile_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("auth.users.user_id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = Column(String(150), nullable=True)
    institution_or_group = Column(String(150), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    bio = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="profile")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = {"schema": "auth"}

    role_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), unique=True, nullable=False)  # owner, viewer, commenter
    description = Column(String(255), nullable=True)

    users = relationship("User", secondary="auth.user_roles", back_populates="roles")


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = {"schema": "auth"}

    user_id = Column(UUID(as_uuid=True), ForeignKey("auth.users.user_id", ondelete="CASCADE"), primary_key=True)
    role_id = Column(UUID(as_uuid=True), ForeignKey("auth.roles.role_id", ondelete="CASCADE"), primary_key=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    __table_args__ = {"schema": "auth"}

    jti = Column(UUID(as_uuid=True), primary_key=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class ResourceAccess(Base):
    __tablename__ = "resource_access"
    __table_args__ = (
        UniqueConstraint("resource_id", "user_id", name="uq_resource_user_access"),
        {"schema": "auth"},
    )

    access_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # логічний ID плану/розкладу зі study_plan
    resource_type = Column(String(50), default="study_plan", nullable=False)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("auth.users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("auth.users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(UUID(as_uuid=True), ForeignKey("auth.roles.role_id", ondelete="RESTRICT"), nullable=False)
    granted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    owner = relationship("User", foreign_keys=[owner_id])
    target_user = relationship("User", foreign_keys=[user_id])
    role = relationship("Role")