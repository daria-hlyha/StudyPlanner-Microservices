
"""
Тестування спільного доступу до дисциплін
навчального плану.
"""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from acl_client import (
    AccessPermissions,
    SharedPlanAccess
)

from dependencies import PaginationParams

from exceptions import (
    NotFoundError,
    ServiceUnavailableError
)

from services import plan_subjects as service


TOKEN = "test-token"

PLAN_ID = uuid4()
SUBJECT_ID = uuid4()


@pytest.fixture
def environment(
    monkeypatch,
    test_user_id,
    other_user_id
):

    connection = MagicMock()
    connection.__enter__.return_value = connection

    monkeypatch.setattr(
        "services.plan_subjects.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        "services.plan_subjects.write_transaction",
        lambda user_id: connection
    )

    plans = MagicMock()

    plans.get_plan_owner_id.return_value = test_user_id

    plans.get_plan.side_effect = (
        lambda connection, user_id, plan_id:
        {"id": PLAN_ID, "user_id": test_user_id}
        if user_id == test_user_id
        and plan_id == PLAN_ID
        else None
    )

    monkeypatch.setattr(
        "services.plan_subjects.plans_repository",
        plans
    )

    monkeypatch.setattr(
        "services.plan_access.repository",
        plans
    )

    repository = MagicMock()

    repository.list_plan_subjects.return_value = (
        [
            {
                "id": SUBJECT_ID,
                "name": "Програмування",
                "short_name": "ПР",
                "academic_year": "2026/2027",
                "semester": 7,
                "assessment_type": "exam"
            }
        ],
        1
    )

    monkeypatch.setattr(
        "services.plan_subjects.repository",
        repository
    )

    shared_access = MagicMock(return_value=[])

    acl_check = MagicMock()

    monkeypatch.setattr(
        "services.plan_access.list_shared_plan_access",
        shared_access
    )

    monkeypatch.setattr(
        "services.plan_access.check_resource_access",
        acl_check
    )

    def set_role(role):

        shared_access.return_value = []

        if role in ("viewer", "commenter"):

            shared_access.return_value = [
                SharedPlanAccess(
                    access_id=uuid4(),
                    resource_id=PLAN_ID,
                    owner_id=test_user_id,
                    user_id=other_user_id,
                    role=role
                )
            ]

        acl_check.return_value = AccessPermissions(
            has_access=role is not None,
            role=role,
            can_view=role is not None,
            can_comment=role in (
                "owner",
                "commenter"
            ),
            can_edit=role == "owner"
        )

    return {
        "connection": connection,
        "plans": plans,
        "repository": repository,
        "shared_access": shared_access,
        "acl_check": acl_check,
        "set_role": set_role
    }


# ==========================================================
# 1. ДОЗВОЛЕНИЙ ПЕРЕГЛЯД ДИСЦИПЛІН
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_list_plan_subjects_allowed(
    environment,
    test_user_id,
    other_user_id,
    role
):

    environment["set_role"](role)

    user_id = (
        test_user_id
        if role == "owner"
        else other_user_id
    )

    result = service.list_plan_subjects(
        user_id=user_id,
        plan_id=PLAN_ID,
        pagination=PaginationParams(),
        token=TOKEN
    )

    assert result.total == 1
    assert result.items[0].id == SUBJECT_ID

    environment["repository"].list_plan_subjects.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        plan_id=PLAN_ID,
        limit=50,
        offset=0
    )

    if role == "owner":

        environment["shared_access"].assert_not_called()

    else:

        environment["shared_access"].assert_called_once_with(
            token=TOKEN,
            user_id=other_user_id
        )


# ==========================================================
# 2. ЗАБОРОНА НЕСАНКЦІОНОВАНОГО ПЕРЕГЛЯДУ
# ==========================================================

def test_list_plan_subjects_denied(
    environment,
    other_user_id
):

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        service.list_plan_subjects(
            user_id=other_user_id,
            plan_id=PLAN_ID,
            pagination=PaginationParams(),
            token=TOKEN
        )

    environment["repository"].list_plan_subjects.assert_not_called()


def test_shared_subjects_without_token(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        service.list_plan_subjects(
            user_id=other_user_id,
            plan_id=PLAN_ID,
            pagination=PaginationParams()
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].list_plan_subjects.assert_not_called()


def test_subjects_of_another_plan_denied(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        service.list_plan_subjects(
            user_id=other_user_id,
            plan_id=uuid4(),
            pagination=PaginationParams(),
            token=TOKEN
        )

    environment["repository"].list_plan_subjects.assert_not_called()


# ==========================================================
# 3. ЗАБОРОНА ЗМІНИ СКЛАДУ ЧУЖОГО ПЛАНУ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
@pytest.mark.parametrize(
    "operation",
    ["add_plan_subject", "delete_plan_subject"]
)
def test_shared_user_cannot_change_subjects(
    environment,
    other_user_id,
    role,
    operation
):

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        getattr(service, operation)(
            user_id=other_user_id,
            plan_id=PLAN_ID,
            subject_id=SUBJECT_ID
        )

    environment["repository"].add_plan_subject.assert_not_called()
    environment["repository"].delete_plan_subject.assert_not_called()
    environment["repository"].has_plan_subject_dependencies.assert_not_called()


# ==========================================================
# 4. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

def test_auth_service_unavailable(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["shared_access"].side_effect = (
        ServiceUnavailableError(
            "Access control service unavailable"
        )
    )

    with pytest.raises(ServiceUnavailableError):

        service.list_plan_subjects(
            user_id=other_user_id,
            plan_id=PLAN_ID,
            pagination=PaginationParams(),
            token=TOKEN
        )

    environment["repository"].list_plan_subjects.assert_not_called()