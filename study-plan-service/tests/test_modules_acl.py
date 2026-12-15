
"""
Тестування спільного доступу до навчальних модулів.

Перевірка прав Owner, Viewer, Commenter
та захисту ресурсів інших користувачів.
"""

from datetime import datetime, timezone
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

from schemas.modules import (
    ModuleCreate,
    ModuleUpdate,
    ModuleReorder
)

from services import modules as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

TOKEN = "test-module-token"

PLAN_ID = uuid4()
MODULE_ID = uuid4()
SUBJECT_ID = uuid4()
ACCESS_ID = uuid4()


@pytest.fixture
def module_record():

    timestamp = datetime.now(timezone.utc)

    return {
        "id": MODULE_ID,
        "plan_id": PLAN_ID,
        "subject_id": SUBJECT_ID,
        "title": "Спільний навчальний модуль",
        "description": None,
        "position": 1,
        "created_at": timestamp,
        "updated_at": timestamp
    }


@pytest.fixture
def acl_environment(
    monkeypatch,
    test_user_id,
    other_user_id,
    module_record
):

    connection = MagicMock()

    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    monkeypatch.setattr(
        "services.modules.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        "services.modules.write_transaction",
        lambda user_id: connection
    )

    # Репозиторій навчальних планів

    plans = MagicMock()

    plans.get_plan_owner_id.return_value = test_user_id

    def get_owned_plan(connection, user_id, plan_id):

        if (
            user_id == test_user_id
            and plan_id == PLAN_ID
        ):
            return {
                "id": PLAN_ID,
                "user_id": test_user_id
            }

        return None

    plans.get_plan.side_effect = get_owned_plan

    monkeypatch.setattr(
        "services.modules.plans_repository",
        plans
    )

    monkeypatch.setattr(
        "services.plan_access.repository",
        plans
    )

    # Репозиторій навчальних модулів

    repository = MagicMock()

    repository.get_module_plan_id.return_value = PLAN_ID

    def get_owned_module(
        connection,
        user_id,
        module_id
    ):

        if (
            user_id == test_user_id
            and module_id == MODULE_ID
        ):
            return module_record

        return None

    repository.get_module.side_effect = get_owned_module

    repository.update_module.return_value = None

    def list_owned_modules(
        connection,
        user_id,
        limit,
        offset,
        plan_id=None,
        subject_id=None,
        search=None
    ):

        if (
            user_id == test_user_id
            and plan_id in (None, PLAN_ID)
        ):
            return [module_record], 1

        return [], 0

    repository.list_modules.side_effect = (
        list_owned_modules
    )

    monkeypatch.setattr(
        "services.modules.repository",
        repository
    )

    # Репозиторії дисциплін та зв'язків

    subjects = MagicMock()

    subjects.get_subject.return_value = {
        "id": SUBJECT_ID,
        "user_id": test_user_id
    }

    links = MagicMock()

    links.plan_subject_exists.return_value = True

    monkeypatch.setattr(
        "services.modules.subjects_repository",
        subjects
    )

    monkeypatch.setattr(
        "services.modules.plan_subjects_repository",
        links
    )

    # Імітація Auth Service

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

        if role in ("viewer", "commenter"):

            shared_access.return_value = [
                SharedPlanAccess(
                    access_id=ACCESS_ID,
                    resource_id=PLAN_ID,
                    owner_id=test_user_id,
                    user_id=other_user_id,
                    role=role
                )
            ]

        else:

            shared_access.return_value = []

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
        "repository": repository,
        "plans": plans,
        "subjects": subjects,
        "links": links,
        "shared_access": shared_access,
        "acl_check": acl_check,
        "set_role": set_role
    }


# ==========================================================
# 2. ПЕРЕГЛЯД МОДУЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_list_modules_allowed(
    acl_environment,
    test_user_id,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    user_id = (
        test_user_id
        if role == "owner"
        else other_user_id
    )

    result = service.list_modules(
        user_id=user_id,
        pagination=PaginationParams(),
        plan_id=PLAN_ID,
        token=TOKEN
    )

    assert result.total == 1
    assert result.items[0].id == MODULE_ID

    environment["repository"].list_modules.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        limit=50,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=None,
        search=None
    )

    if role == "owner":

        environment["shared_access"].assert_not_called()

    else:

        environment["shared_access"].assert_called_once_with(
            token=TOKEN,
            user_id=other_user_id
        )


@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_get_module_allowed(
    acl_environment,
    test_user_id,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    user_id = (
        test_user_id
        if role == "owner"
        else other_user_id
    )

    result = service.get_module(
        user_id=user_id,
        module_id=MODULE_ID,
        token=TOKEN
    )

    assert result.id == MODULE_ID
    assert result.plan_id == PLAN_ID

    environment["repository"].get_module.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        module_id=MODULE_ID
    )


# ==========================================================
# 3. ЗАБОРОНА НЕСАНКЦІОНОВАНОГО ДОСТУПУ
# ==========================================================

def test_list_modules_denied(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        service.list_modules(
            user_id=other_user_id,
            pagination=PaginationParams(),
            plan_id=PLAN_ID,
            token=TOKEN
        )

    environment["repository"].list_modules.assert_not_called()
    environment["acl_check"].assert_not_called()


def test_get_module_denied(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        service.get_module(
            user_id=other_user_id,
            module_id=MODULE_ID,
            token=TOKEN
        )

    environment["repository"].get_module.assert_not_called()


def test_module_from_another_plan(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"]("viewer")

    environment[
        "repository"
    ].get_module_plan_id.return_value = uuid4()

    with pytest.raises(NotFoundError):

        service.get_module(
            user_id=other_user_id,
            module_id=MODULE_ID,
            token=TOKEN
        )

    environment["repository"].get_module.assert_not_called()
    environment["acl_check"].assert_not_called()


def test_module_not_found(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment[
        "repository"
    ].get_module_plan_id.return_value = None

    with pytest.raises(NotFoundError):

        service.get_module(
            user_id=other_user_id,
            module_id=MODULE_ID,
            token=TOKEN
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].get_module.assert_not_called()


def test_shared_module_without_token(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        service.get_module(
            user_id=other_user_id,
            module_id=MODULE_ID
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].get_module.assert_not_called()


# ==========================================================
# 4. ФІЛЬТРАЦІЯ ТА ІЗОЛЯЦІЯ ДАНИХ
# ==========================================================

def test_list_without_plan_only_own_modules(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"]("viewer")

    result = service.list_modules(
        user_id=other_user_id,
        pagination=PaginationParams(),
        token=TOKEN
    )

    assert result.total == 0
    assert result.items == []

    environment["repository"].list_modules.assert_called_once_with(
        connection=environment["connection"],
        user_id=other_user_id,
        limit=50,
        offset=0,
        plan_id=None,
        subject_id=None,
        search=None
    )

    environment["shared_access"].assert_not_called()


def test_shared_plan_subject_allowed(
    acl_environment,
    test_user_id,
    other_user_id
):

    environment = acl_environment

    environment["set_role"]("viewer")

    result = service.list_modules(
        user_id=other_user_id,
        pagination=PaginationParams(),
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        token=TOKEN
    )

    assert result.total == 1

    environment["links"].plan_subject_exists.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID
    )


def test_unassigned_subject_denied(
    acl_environment,
    other_user_id
):

    environment = acl_environment

    environment["set_role"]("viewer")

    environment[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(NotFoundError):

        service.list_modules(
            user_id=other_user_id,
            pagination=PaginationParams(),
            plan_id=PLAN_ID,
            subject_id=uuid4(),
            token=TOKEN
        )

    environment["subjects"].get_subject.assert_not_called()
    environment["repository"].list_modules.assert_not_called()


# ==========================================================
# 5. ЗАБОРОНА ЗМІНИ ЧУЖИХ МОДУЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_create(
    acl_environment,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    data = ModuleCreate(
        plan_id=PLAN_ID,
        title="Несанкціонований модуль"
    )

    with pytest.raises(NotFoundError):

        service.create_module(
            user_id=other_user_id,
            data=data
        )

    environment["repository"].create_module.assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_update(
    acl_environment,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.update_module(
            user_id=other_user_id,
            module_id=MODULE_ID,
            data=ModuleUpdate(
                title="Несанкціонована зміна"
            )
        )

    environment["repository"].update_module.assert_called_once_with(
        connection=environment["connection"],
        user_id=other_user_id,
        module_id=MODULE_ID,
        data={
            "title": "Несанкціонована зміна"
        }
    )


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_delete(
    acl_environment,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.delete_module(
            user_id=other_user_id,
            module_id=MODULE_ID
        )

    environment["repository"].delete_module.assert_not_called()
    environment["repository"].delete_module_tasks.assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_reorder(
    acl_environment,
    other_user_id,
    role
):

    environment = acl_environment

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.reorder_modules(
            user_id=other_user_id,
            data=ModuleReorder(
                plan_id=PLAN_ID,
                subject_id=SUBJECT_ID,
                module_ids=[MODULE_ID]
            )
        )

    environment["repository"].reorder_modules.assert_not_called()


# ==========================================================
# 6. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "operation",
    ["list_modules", "get_module"]
)
def test_auth_service_unavailable(
    acl_environment,
    other_user_id,
    operation
):

    environment = acl_environment

    environment["set_role"]("viewer")

    environment["shared_access"].side_effect = (
        ServiceUnavailableError(
            "Access control service unavailable"
        )
    )

    with pytest.raises(ServiceUnavailableError):

        if operation == "list_modules":

            service.list_modules(
                user_id=other_user_id,
                pagination=PaginationParams(),
                plan_id=PLAN_ID,
                token=TOKEN
            )

        else:

            service.get_module(
                user_id=other_user_id,
                module_id=MODULE_ID,
                token=TOKEN
            )

    environment["repository"].get_module.assert_not_called()
    environment["repository"].list_modules.assert_not_called()
