"""
Тестування інтеграції ACL у навчальні плани.

Перевірка доступу власника, viewer, commenter
та стороннього користувача.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from acl_client import validate_access_response, SharedPlanAccess

from exceptions import (
    NotFoundError,
    ServiceUnavailableError
)

from schemas.plans import PlanUpdate

from services import plans as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

OWNER_ID = UUID(
    "11111111-1111-4111-8111-111111111111"
)

OTHER_USER_ID = UUID(
    "22222222-2222-4222-8222-222222222222"
)

PLAN_ID = UUID(
    "33333333-3333-4333-8333-333333333333"
)


@pytest.fixture
def plan_record():

    timestamp = datetime(
        2026, 12, 11, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": PLAN_ID,
        "user_id": OWNER_ID,
        "plan_type": "academic",
        "title": "Спільний навчальний план",
        "description": "Тестовий план ACL",
        "start_date": None,
        "end_date": None,
        "created_at": timestamp,
        "updated_at": timestamp
    }


@pytest.fixture
def connection():

    connection = MagicMock()

    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    return connection


@pytest.fixture
def repository(
    monkeypatch,
    connection,
    plan_record
):

    monkeypatch.setattr(
        "services.plans.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        "services.plans.write_transaction",
        lambda user_id: connection
    )

    repository = MagicMock()

    repository.get_plan_owner_id.return_value = OWNER_ID

    # Імітація перевірки власності в PostgreSQL

    def get_plan(connection, user_id, plan_id):

        if (
            user_id == OWNER_ID
            and plan_id == PLAN_ID
        ):
            return plan_record

        return None

    repository.get_plan.side_effect = get_plan

    repository.get_plan_subjects.return_value = []
    repository.get_plan_modules.return_value = []
    repository.get_plan_tasks.return_value = []
    repository.get_plan_sessions.return_value = []
    repository.get_plan_events.return_value = []

    monkeypatch.setattr(
        "services.plans.repository",
        repository
    )

    monkeypatch.setattr(
        "services.plan_access.repository",
        repository
    )

    return repository


@pytest.fixture
def set_role(monkeypatch):
    """
    Імітація відповіді Auth Service з використанням
    справжньої функції валідації ACL.
    """

    def configure(role):

        def check_access(
            resource_id,
            user_id,
            owner_id
        ):

            has_access = role is not None

            payload = {
                "resource_id": str(resource_id),
                "user_id": str(user_id),
                "role": role,
                "has_access": has_access,
                "can_view": has_access,
                "can_comment": role in (
                    "owner",
                    "commenter"
                ),
                "can_edit": role == "owner"
            }

            return validate_access_response(
                payload,
                resource_id,
                user_id,
                owner_id
            )

        acl = MagicMock(
            side_effect=check_access
        )

        monkeypatch.setattr(
            "services.plan_access.check_resource_access",
            acl
        )

        grants = []
        if role is not None:
            grants = [SharedPlanAccess(
                access_id=uuid4(), resource_id=PLAN_ID,
                owner_id=OWNER_ID, user_id=OTHER_USER_ID,
                role=role if role in ("viewer", "commenter") else "viewer"
            )]
        monkeypatch.setattr(
            "services.plan_access.list_shared_plan_access",
            MagicMock(return_value=grants)
        )
        return acl

    return configure


# ==========================================================
# 2. ДОСТУП ДО НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@pytest.mark.parametrize(
    "role,user_id",
    [
        ("owner", OWNER_ID),
        ("viewer", OTHER_USER_ID),
        ("commenter", OTHER_USER_ID)
    ]
)
def test_plan_view_allowed(
    role,
    user_id,
    repository,
    connection,
    set_role
):

    acl = set_role(role)

    result = service.get_plan(
        user_id,
        PLAN_ID, token="test-token"
    )

    assert result.id == PLAN_ID
    assert result.user_id == OWNER_ID

    acl.assert_called_once_with(
        resource_id=PLAN_ID,
        user_id=user_id,
        owner_id=OWNER_ID
    )

    repository.get_plan.assert_called_once_with(
        connection=connection,
        user_id=OWNER_ID,
        plan_id=PLAN_ID
    )


def test_plan_view_denied(
    repository,
    set_role
):

    set_role(None)

    with pytest.raises(NotFoundError):

        service.get_plan(
            OTHER_USER_ID,
            PLAN_ID, token="test-token"
        )

    repository.get_plan.assert_not_called()


def test_nonexistent_plan(
    repository,
    set_role
):

    acl = set_role("viewer")

    repository.get_plan_owner_id.return_value = None

    with pytest.raises(NotFoundError):

        service.get_plan(
            OTHER_USER_ID,
            PLAN_ID, token="test-token"
        )

    acl.assert_not_called()

    repository.get_plan.assert_not_called()


# ==========================================================
# 3. ДОСТУП ДО СТРУКТУРИ ПЛАНУ
# ==========================================================

@pytest.mark.parametrize(
    "role,user_id",
    [
        ("owner", OWNER_ID),
        ("viewer", OTHER_USER_ID),
        ("commenter", OTHER_USER_ID)
    ]
)
def test_plan_structure_allowed(
    role,
    user_id,
    repository,
    connection,
    set_role
):

    acl = set_role(role)

    result = service.get_plan_structure(
        user_id,
        PLAN_ID, token="test-token"
    )

    assert result.plan.id == PLAN_ID
    assert result.plan.user_id == OWNER_ID

    acl.assert_called_once_with(
        resource_id=PLAN_ID,
        user_id=user_id,
        owner_id=OWNER_ID
    )

    methods = [
        "get_plan",
        "get_plan_subjects",
        "get_plan_modules",
        "get_plan_tasks",
        "get_plan_sessions",
        "get_plan_events"
    ]

    for method in methods:

        getattr(
            repository,
            method
        ).assert_called_once_with(
            connection=connection,
            user_id=OWNER_ID,
            plan_id=PLAN_ID
        )


def test_plan_structure_denied(
    repository,
    set_role
):

    set_role(None)

    with pytest.raises(NotFoundError):

        service.get_plan_structure(
            OTHER_USER_ID,
            PLAN_ID, token="test-token"
        )

    repository.get_plan.assert_not_called()
    repository.get_plan_subjects.assert_not_called()
    repository.get_plan_modules.assert_not_called()
    repository.get_plan_tasks.assert_not_called()
    repository.get_plan_sessions.assert_not_called()
    repository.get_plan_events.assert_not_called()


# ==========================================================
# 4. ЗАБОРОНА РЕДАГУВАННЯ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter", None]
)
def test_non_owner_cannot_update(
    role,
    repository,
    set_role
):

    acl = set_role(role)

    data = PlanUpdate(
        title="Несанкціонована зміна"
    )

    with pytest.raises(NotFoundError):

        service.update_plan(
            OTHER_USER_ID,
            PLAN_ID,
            data
        )

    repository.update_plan.assert_not_called()

    acl.assert_not_called()


# ==========================================================
# 5. ЗАБОРОНА ВИДАЛЕННЯ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter", None]
)
def test_non_owner_cannot_delete(
    role,
    repository,
    set_role
):

    acl = set_role(role)

    with pytest.raises(NotFoundError):

        service.delete_plan(
            OTHER_USER_ID,
            PLAN_ID
        )

    repository.delete_plan.assert_not_called()

    acl.assert_not_called()


# ==========================================================
# 6. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "operation",
    ["get_plan", "get_plan_structure"]
)
def test_acl_unavailable(
    operation,
    repository,
    set_role
):

    acl = set_role("viewer")

    acl.side_effect = ServiceUnavailableError(
        "Access control service unavailable"
    )

    with pytest.raises(ServiceUnavailableError):

        getattr(
            service,
            operation
        )(
            OTHER_USER_ID,
            PLAN_ID, token="test-token"
        )

    repository.get_plan.assert_not_called()


# ==========================================================
# 7. НЕКОРЕКТНИЙ ДОЗВІЛ OWNER
# ==========================================================

@pytest.mark.parametrize(
    "operation",
    ["get_plan", "get_plan_structure"]
)
def test_fake_owner_rejected(
    operation,
    repository,
    set_role
):

    set_role("owner")

    with pytest.raises(ServiceUnavailableError):

        getattr(
            service,
            operation
        )(
            OTHER_USER_ID,
            PLAN_ID, token="test-token"
        )

    repository.get_plan.assert_not_called()


@pytest.mark.parametrize("operation", ["get_plan", "get_plan_structure"])
def test_wrong_grant_owner(operation, repository, set_role, monkeypatch):
    acl = set_role("viewer")
    grant = SharedPlanAccess(uuid4(), PLAN_ID, uuid4(), OTHER_USER_ID, "viewer")
    monkeypatch.setattr("services.plan_access.list_shared_plan_access", MagicMock(return_value=[grant]))
    with pytest.raises(NotFoundError):
        getattr(service, operation)(OTHER_USER_ID, PLAN_ID, token="test-token")
    acl.assert_not_called()
    repository.get_plan.assert_not_called()
    for method in ("get_plan_subjects", "get_plan_modules", "get_plan_tasks", "get_plan_sessions", "get_plan_events"):
        getattr(repository, method).assert_not_called()
