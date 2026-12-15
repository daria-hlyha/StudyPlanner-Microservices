
"""
Перевірка прав доступу до навчальних планів.

Модуль об'єднує перевірку фактичного власника
навчального плану та прав доступу через Auth Service.
"""

from dataclasses import dataclass
from uuid import UUID

from psycopg import Connection

from acl_client import (
    AccessPermissions,
    check_resource_access,
    list_shared_plan_access
)
from repositories import plans as repository

from exceptions import (
    NotFoundError,
    ForbiddenError
)

from repositories import modules as modules_repository
from repositories import tasks as tasks_repository


# ==========================================================
# 1. МОДЕЛЬ ДОСТУПУ ДО НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@dataclass(frozen=True)
class PlanAccess:

    plan_id: UUID
    user_id: UUID
    owner_id: UUID
    permissions: AccessPermissions


# ==========================================================
# 2. ОТРИМАННЯ ПРАВ ДОСТУПУ
# ==========================================================


def get_plan_access(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanAccess:
    """Отримання прав поточного користувача до плану."""

    # 1. Отримання фактичного власника плану

    owner_id = repository.get_plan_owner_id(
        connection=connection,
        plan_id=plan_id
    )

    if owner_id is None:
        raise NotFoundError(
            "Study plan not found"
        )

    # 2. Власник має повний доступ до власного плану

    if user_id == owner_id:

        permissions = check_resource_access(
            resource_id=plan_id,
            user_id=user_id,
            owner_id=owner_id
        )

        return PlanAccess(
            plan_id=plan_id,
            user_id=user_id,
            owner_id=owner_id,
            permissions=permissions
        )

    # 3. Для спільного доступу необхідний JWT

    if not token:
        raise NotFoundError(
            "Study plan not found"
        )

    # 4. Отримання дозволів поточного користувача

    shared_access = list_shared_plan_access(
        token=token,
        user_id=user_id
    )

    # 5. Пошук дозволу від фактичного власника

    grant = next(
        (
            item
            for item in shared_access
            if (
                item.resource_id == plan_id
                and item.owner_id == owner_id
                and item.user_id == user_id
                and item.role in ("viewer", "commenter")
            )
        ),
        None
    )

    if grant is None:
        raise NotFoundError(
            "Study plan not found"
        )

    # 6. Перевірка актуальних прав доступу

    permissions = check_resource_access(
        resource_id=plan_id,
        user_id=user_id,
        owner_id=owner_id
    )

    if (
        not permissions.has_access
        or not permissions.can_view
        or permissions.role != grant.role
    ):
        raise NotFoundError(
            "Study plan not found"
        )

    # 7. Повернення перевірених прав доступу

    return PlanAccess(
        plan_id=plan_id,
        user_id=user_id,
        owner_id=owner_id,
        permissions=permissions
    )


# ==========================================================
# 3. ПЕРЕВІРКА ПРАВА ПЕРЕГЛЯДУ
# ==========================================================


def require_plan_view(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanAccess:
    """Перевірка дозволу на перегляд навчального плану."""

    access = get_plan_access(
        connection=connection,
        user_id=user_id,
        plan_id=plan_id,
        token=token
    )

    if not access.permissions.can_view:
        raise NotFoundError(
            "Study plan not found"
        )

    return access


# ==========================================================
# 4. ПЕРЕВІРКА ПРАВА КОМЕНТУВАННЯ
# ==========================================================


def require_plan_comment(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanAccess:
    """Перевірка дозволу на коментування плану."""

    access = require_plan_view(
        connection=connection,
        user_id=user_id,
        plan_id=plan_id,
        token=token
    )

    if not access.permissions.can_comment:
        raise ForbiddenError(
            "Comment permission required"
        )

    return access


# ==========================================================
# 5. ПЕРЕВІРКА ПРАВА РЕДАГУВАННЯ
# ==========================================================


def require_plan_edit(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanAccess:
    """Перевірка дозволу на редагування навчального плану."""

    access = require_plan_view(
        connection=connection,
        user_id=user_id,
        plan_id=plan_id,
        token=token
    )

    if (
        user_id != access.owner_id
        or not access.permissions.can_edit
    ):
        raise ForbiddenError(
            "Edit permission required"
        )

    return access


# ==========================================================
# 6. ВИЗНАЧЕННЯ ПЛАНУ ПОВ'ЯЗАНИХ РЕСУРСІВ
# ==========================================================

def resolve_read_context(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID | None = None,
    task_id: UUID | None = None,
    module_id: UUID | None = None,
    token: str | None = None
) -> tuple[UUID, UUID | None]:
    """Визначення власника та дозволеного плану для читання."""

    effective_plan_id = plan_id
    task_context = None

    # Визначення плану навчального модуля
    if module_id is not None:

        module_plan_id = (
            modules_repository.get_module_plan_id(
                connection=connection,
                module_id=module_id
            )
        )

        if module_plan_id is None:
            raise NotFoundError(
                "Study module not found"
            )

        if (
            effective_plan_id is not None
            and effective_plan_id != module_plan_id
        ):
            raise NotFoundError(
                "Study module not found"
            )

        effective_plan_id = module_plan_id

    # Визначення контексту навчального завдання
    if task_id is not None:

        task_context = tasks_repository.get_task_context(
            connection=connection,
            task_id=task_id
        )

        if task_context is None:
            raise NotFoundError(
                "Study task not found"
            )

        task_plan_id = task_context["plan_id"]

        if (
            effective_plan_id is not None
            and effective_plan_id != task_plan_id
        ):
            raise NotFoundError(
                "Study task not found"
            )

        effective_plan_id = task_plan_id

    # За замовчуванням доступ лише до власних ресурсів
    owner_id = user_id

    # Перевірка ACL конкретного навчального плану
    if effective_plan_id is not None:

        access = require_plan_view(
            connection=connection,
            user_id=user_id,
            plan_id=effective_plan_id,
            token=token
        )

        owner_id = access.owner_id

    # Перевірка відповідності власника завдання
    if task_context is not None:

        if task_context["user_id"] != owner_id:

            raise NotFoundError(
                "Study task not found"
            )

    return owner_id, effective_plan_id


# ==========================================================
# 7. ПЕРЕВІРКА ДОСТУПУ ДО ОКРЕМОГО РЕСУРСУ
# ==========================================================

def require_resource_view(
    connection: Connection,
    user_id: UUID,
    context: dict | None,
    not_found_message: str,
    token: str | None = None
) -> UUID:
    """Повернення власника дозволеного навчального ресурсу."""

    if context is None:

        raise NotFoundError(
            not_found_message
        )

    owner_id = context["user_id"]
    plan_id = context["plan_id"]

    # Власник може переглядати власний ресурс
    if user_id == owner_id:

        return owner_id

    # Особисті ресурси без плану не поширюються
    if plan_id is None:

        raise NotFoundError(
            not_found_message
        )

    # Перевірка спільного доступу до плану
    access = require_plan_view(
        connection=connection,
        user_id=user_id,
        plan_id=plan_id,
        token=token
    )

    # Власник ресурсу повинен бути власником плану
    if access.owner_id != owner_id:

        raise NotFoundError(
            not_found_message
        )

    return owner_id
