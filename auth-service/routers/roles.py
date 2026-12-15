from typing import List, Tuple
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from models import ResourceAccess, Role, User
from schemas import (
    AccessCheckResponse,
    ResourceAccessGrantRequest,
    ResourceAccessResponse,
    ResourceAccessUpdateRequest,
    RoleResponse,
    UserRoleAssignRequest,
    UserRolesResponse,
)

router = APIRouter(prefix="/api/v1/roles", tags=["Roles & Access Control"])


def serialize_access(access: ResourceAccess) -> ResourceAccessResponse:
    return ResourceAccessResponse(
        access_id=access.access_id,
        resource_id=access.resource_id,
        resource_type=access.resource_type,
        owner_id=access.owner_id,
        user_id=access.user_id,
        username=access.target_user.username,
        full_name=access.target_user.profile.full_name if access.target_user.profile else None,
        role=access.role.name,
        granted_at=access.granted_at,
    )


# ----------------------------------------------------------------------
# 1. Системні ролі користувачів
# ----------------------------------------------------------------------

@router.get("", response_model=List[RoleResponse])
def list_roles(db: Session = Depends(get_db)):
    """Отримати довідник усіх доступних ролей у системі."""
    return db.query(Role).all()


@router.get("/users/{user_id}", response_model=UserRolesResponse)
def get_user_roles(
    user_id: UUID,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Отримати список ролей конкретного користувача."""
    user = db.query(User).filter(User.user_id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    return UserRolesResponse(
        user_id=user.user_id,
        username=user.username,
        roles=user.roles,
    )


@router.post("/users/{user_id}", response_model=UserRolesResponse, status_code=status.HTTP_200_OK)
def assign_role_to_user(
    user_id: UUID,
    data: UserRoleAssignRequest,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Призначити системну роль користувачу."""
    user = db.query(User).filter(User.user_id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    role = db.query(Role).filter(Role.name == data.role_name).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    if role not in user.roles:
        user.roles.append(role)
        db.commit()
        db.refresh(user)

    return UserRolesResponse(
        user_id=user.user_id,
        username=user.username,
        roles=user.roles,
    )


@router.delete("/users/{user_id}/{role_name}", response_model=UserRolesResponse)
def revoke_role_from_user(
    user_id: UUID,
    role_name: str,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Відкликати системну роль у користувача."""
    user = db.query(User).filter(User.user_id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    role = db.query(Role).filter(Role.name == role_name).first()
    if not role or role not in user.roles:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User does not have this role")

    if len(user.roles) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove the last remaining role from user",
        )

    user.roles.remove(role)
    db.commit()
    db.refresh(user)

    return UserRolesResponse(
        user_id=user.user_id,
        username=user.username,
        roles=user.roles,
    )


# ----------------------------------------------------------------------
# 2. Рівні доступу до навчальних планів / розкладів (ACL)
# ----------------------------------------------------------------------

@router.post("/access", response_model=ResourceAccessResponse, status_code=status.HTTP_201_CREATED)
def grant_resource_access(
    data: ResourceAccessGrantRequest,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Надати іншому користувачу доступ до навчального плану або розкладу (viewer / commenter)."""
    owner, _ = current

    if owner.user_id == data.target_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owner already has full access to their own resource",
        )

    target_user = (
        db.query(User)
        .filter(User.user_id == data.target_user_id, User.is_active.is_(True))
        .first()
    )
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found")

    role = db.query(Role).filter(Role.name == data.role_name).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    existing = (
        db.query(ResourceAccess)
        .filter(
            ResourceAccess.resource_id == data.resource_id,
            ResourceAccess.user_id == data.target_user_id,
        )
        .first()
    )
    if existing:
        if existing.owner_id != owner.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the resource owner can modify access permissions",
            )
        existing.role_id = role.role_id
        db.commit()
        db.refresh(existing)
        return serialize_access(existing)

    new_access = ResourceAccess(
        resource_id=data.resource_id,
        resource_type=data.resource_type,
        owner_id=owner.user_id,
        user_id=data.target_user_id,
        role_id=role.role_id,
    )
    db.add(new_access)
    db.commit()
    db.refresh(new_access)
    return serialize_access(new_access)


@router.get("/access/resource/{resource_id}", response_model=List[ResourceAccessResponse])
def list_resource_access(
    resource_id: UUID,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Отримати список користувачів, яким надано доступ до вказаного плану/розкладу."""
    records = (
        db.query(ResourceAccess)
        .filter(ResourceAccess.resource_id == resource_id)
        .all()
    )
    return [serialize_access(r) for r in records]


@router.get("/access/my", response_model=List[ResourceAccessResponse])
def list_my_shared_access(
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Отримати список планів/розкладів, до яких поточному користувачу відкрито спільний доступ."""
    user, _ = current
    records = (
        db.query(ResourceAccess)
        .filter(ResourceAccess.user_id == user.user_id)
        .all()
    )
    return [serialize_access(r) for r in records]


@router.patch("/access/{access_id}", response_model=ResourceAccessResponse)
def update_resource_access(
    access_id: UUID,
    data: ResourceAccessUpdateRequest,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Змінити рівень доступу (viewer <-> commenter) для наданого дозволу."""
    user, _ = current
    record = db.query(ResourceAccess).filter(ResourceAccess.access_id == access_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access record not found")

    if record.owner_id != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the resource owner can update access level",
        )

    role = db.query(Role).filter(Role.name == data.role_name).first()
    record.role_id = role.role_id
    db.commit()
    db.refresh(record)
    return serialize_access(record)


@router.delete("/access/{access_id}", status_code=status.HTTP_200_OK)
def revoke_resource_access(
    access_id: UUID,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Скасувати спільний доступ до навчального плану або розкладу."""
    user, _ = current
    record = db.query(ResourceAccess).filter(ResourceAccess.access_id == access_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access record not found")

    if record.owner_id != user.user_id and record.user_id != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to revoke this access",
        )

    db.delete(record)
    db.commit()
    return {"message": "Access revoked successfully"}


@router.get("/access/check", response_model=AccessCheckResponse)
def check_resource_access(
    resource_id: UUID = Query(..., description="UUID навчального плану/розкладу"),
    user_id: UUID = Query(..., description="UUID користувача"),
    owner_id: UUID = Query(..., description="UUID власника ресурсу (із study-plan-service)"),
    db: Session = Depends(get_db),
):
    """Міжсервісна перевірка прав доступу користувача до ресурсу."""
    if user_id == owner_id:
        return AccessCheckResponse(
            has_access=True,
            resource_id=resource_id,
            user_id=user_id,
            role="owner",
            can_view=True,
            can_comment=True,
            can_edit=True,
        )

    record = (
        db.query(ResourceAccess)
        .filter(
            ResourceAccess.resource_id == resource_id,
            ResourceAccess.user_id == user_id,
        )
        .first()
    )
    if not record:
        return AccessCheckResponse(
            has_access=False,
            resource_id=resource_id,
            user_id=user_id,
            role=None,
            can_view=False,
            can_comment=False,
            can_edit=False,
        )

    role_name = record.role.name
    return AccessCheckResponse(
        has_access=True,
        resource_id=resource_id,
        user_id=user_id,
        role=role_name,
        can_view=role_name in ("owner", "viewer", "commenter"),
        can_comment=role_name in ("owner", "commenter"),
        can_edit=role_name == "owner",
    )