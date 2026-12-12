
"""
Тестування спільного доступу до навчальних завдань.

Перевірка прямих та успадкованих зв'язків,
прав доступу і захисту особистих завдань.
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

from schemas.tasks import (
    TaskCreate,
    TaskUpdate
)

from services import tasks as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

TOKEN = "test-token"

PLAN_ID = uuid4()
MODULE_ID = uuid4()
SUBJECT_ID = uuid4()
TASK_ID = uuid4()


@pytest.fixture
def environment(
    monkeypatch,
    test_user_id,
    other_user_id
):

    connection = MagicMock()
    connection.__enter__.return_value = connection

    timestamp = datetime.now(timezone.utc)

    task_record = {
        "id": TASK_ID,
        "user_id": test_user_id,
        "plan_id": PLAN_ID,
        "subject_id": SUBJECT_ID,
        "module_id": MODULE_ID,
        "task_type": "practical_work",
        "task_number": 1,
        "title": "Спільне навчальне завдання",
        "description": None,
        "direct_links": {
            "plan_id": None,
            "subject_id": None,
            "module_id": str(MODULE_ID)
        },
        "created_at": timestamp,
        "updated_at": timestamp
    }

    monkeypatch.setattr(
        "services.tasks.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        "services.tasks.write_transaction",
        lambda user_id: connection
    )

    # Репозиторій навчальних планів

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
        "services.tasks.plans_repository",
        plans
    )

    monkeypatch.setattr(
        "services.plan_access.repository",
        plans
    )

    # Репозиторій модулів

    modules = MagicMock()

    modules.get_module_plan_id.return_value = PLAN_ID

    modules.get_module.side_effect = (
        lambda connection, user_id, module_id:
        {
            "id": MODULE_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
        if user_id == test_user_id
        and module_id == MODULE_ID
        else None
    )

    monkeypatch.setattr(
        "services.tasks.modules_repository",
        modules
    )

    # Репозиторії дисциплін

    subjects = MagicMock()

    subjects.get_subject.return_value = {
        "id": SUBJECT_ID,
        "user_id": test_user_id
    }

    links = MagicMock()

    links.plan_subject_exists.return_value = True

    monkeypatch.setattr(
        "services.tasks.subjects_repository",
        subjects
    )

    monkeypatch.setattr(
        "services.tasks.plan_subjects_repository",
        links
    )

    # Репозиторій навчальних завдань

    repository = MagicMock()

    repository.get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": PLAN_ID
    }

    def get_owned_task(
        connection,
        user_id,
        task_id
    ):

        if (
            user_id == test_user_id
            and task_id == TASK_ID
        ):
            return task_record

        return None

    repository.get_task.side_effect = get_owned_task

    def list_owned_tasks(
        connection,
        user_id,
        limit,
        offset,
        plan_id=None,
        subject_id=None,
        module_id=None,
        task_type=None,
        search=None
    ):

        if (
            user_id == test_user_id
            and plan_id in (None, PLAN_ID)
        ):
            return [task_record], 1

        return [], 0

    repository.list_tasks.side_effect = list_owned_tasks

    monkeypatch.setattr(
        "services.tasks.repository",
        repository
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
        "modules": modules,
        "subjects": subjects,
        "links": links,
        "repository": repository,
        "task_record": task_record,
        "shared_access": shared_access,
        "acl_check": acl_check,
        "set_role": set_role
    }


# ==========================================================
# 2. ДОЗВОЛЕНИЙ ПЕРЕГЛЯД
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_list_tasks_allowed(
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

    result = service.list_tasks(
        user_id=user_id,
        pagination=PaginationParams(),
        plan_id=PLAN_ID,
        token=TOKEN
    )

    assert result.total == 1
    assert result.items[0].id == TASK_ID

    environment["repository"].list_tasks.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        limit=50,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=None,
        module_id=None,
        task_type=None,
        search=None
    )


@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_get_task_allowed(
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

    result = service.get_task(
        user_id=user_id,
        task_id=TASK_ID,
        token=TOKEN
    )

    assert result.id == TASK_ID
    assert result.plan_id == PLAN_ID

    environment["repository"].get_task.assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        task_id=TASK_ID
    )


def test_tasks_by_shared_module(
    environment,
    test_user_id,
    other_user_id
):

    environment["set_role"]("viewer")

    result = service.list_tasks(
        user_id=other_user_id,
        pagination=PaginationParams(),
        module_id=MODULE_ID,
        token=TOKEN
    )

    assert result.total == 1

    arguments = (
        environment["repository"]
        .list_tasks.call_args.kwargs
    )

    assert arguments["user_id"] == test_user_id
    assert arguments["plan_id"] == PLAN_ID
    assert arguments["module_id"] == MODULE_ID


def test_shared_direct_plan_task(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["task_record"]["module_id"] = None

    environment["task_record"]["direct_links"] = {
        "plan_id": str(PLAN_ID),
        "subject_id": str(SUBJECT_ID),
        "module_id": None
    }

    result = service.get_task(
        user_id=other_user_id,
        task_id=TASK_ID,
        token=TOKEN
    )

    assert result.plan_id == PLAN_ID
    assert result.module_id is None
    assert result.direct_links.plan_id == PLAN_ID


# ==========================================================
# 3. ЗАБОРОНА НЕСАНКЦІОНОВАНОГО ДОСТУПУ
# ==========================================================

def test_list_tasks_denied(
    environment,
    other_user_id
):

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        service.list_tasks(
            user_id=other_user_id,
            pagination=PaginationParams(),
            plan_id=PLAN_ID,
            token=TOKEN
        )

    environment["repository"].list_tasks.assert_not_called()


def test_get_task_denied(
    environment,
    other_user_id
):

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        service.get_task(
            user_id=other_user_id,
            task_id=TASK_ID,
            token=TOKEN
        )

    environment["repository"].get_task.assert_not_called()


def test_personal_task_denied(
    environment,
    test_user_id,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["repository"].get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": None
    }

    with pytest.raises(NotFoundError):

        service.get_task(
            user_id=other_user_id,
            task_id=TASK_ID,
            token=TOKEN
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].get_task.assert_not_called()


def test_owner_can_read_personal_task(
    environment,
    test_user_id
):

    environment["set_role"]("owner")

    environment["repository"].get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": None
    }

    environment["task_record"].update({
        "plan_id": None,
        "subject_id": None,
        "module_id": None,
        "direct_links": {
            "plan_id": None,
            "subject_id": None,
            "module_id": None
        }
    })

    result = service.get_task(
        user_id=test_user_id,
        task_id=TASK_ID
    )

    assert result.id == TASK_ID
    assert result.plan_id is None

    environment["shared_access"].assert_not_called()


def test_task_owner_mismatch(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["repository"].get_task_context.return_value = {
        "user_id": uuid4(),
        "plan_id": PLAN_ID
    }

    with pytest.raises(NotFoundError):

        service.get_task(
            user_id=other_user_id,
            task_id=TASK_ID,
            token=TOKEN
        )

    environment["repository"].get_task.assert_not_called()


def test_shared_task_without_token(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        service.get_task(
            user_id=other_user_id,
            task_id=TASK_ID
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].get_task.assert_not_called()


def test_missing_task(
    environment,
    other_user_id
):

    environment["repository"].get_task_context.return_value = None

    with pytest.raises(NotFoundError):

        service.get_task(
            user_id=other_user_id,
            task_id=TASK_ID,
            token=TOKEN
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].get_task.assert_not_called()


# ==========================================================
# 4. ФІЛЬТРАЦІЯ ТА ІЗОЛЯЦІЯ ДАНИХ
# ==========================================================

def test_module_plan_mismatch(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        service.list_tasks(
            user_id=other_user_id,
            pagination=PaginationParams(),
            plan_id=uuid4(),
            module_id=MODULE_ID,
            token=TOKEN
        )

    environment["shared_access"].assert_not_called()
    environment["repository"].list_tasks.assert_not_called()


def test_missing_module(
    environment,
    other_user_id
):

    environment["modules"].get_module_plan_id.return_value = None

    with pytest.raises(NotFoundError):

        service.list_tasks(
            user_id=other_user_id,
            pagination=PaginationParams(),
            module_id=MODULE_ID,
            token=TOKEN
        )

    environment["repository"].list_tasks.assert_not_called()


def test_unassigned_subject_denied(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["links"].plan_subject_exists.return_value = False

    with pytest.raises(NotFoundError):

        service.list_tasks(
            user_id=other_user_id,
            pagination=PaginationParams(),
            plan_id=PLAN_ID,
            subject_id=uuid4(),
            token=TOKEN
        )

    environment["subjects"].get_subject.assert_not_called()
    environment["repository"].list_tasks.assert_not_called()


def test_assigned_subject_allowed(
    environment,
    test_user_id,
    other_user_id
):

    environment["set_role"]("commenter")

    result = service.list_tasks(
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


def test_list_without_plan_only_own_tasks(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    result = service.list_tasks(
        user_id=other_user_id,
        pagination=PaginationParams(),
        token=TOKEN
    )

    assert result.total == 0
    assert result.items == []

    arguments = (
        environment["repository"]
        .list_tasks.call_args.kwargs
    )

    assert arguments["user_id"] == other_user_id
    assert arguments["plan_id"] is None

    environment["shared_access"].assert_not_called()


# ==========================================================
# 5. ЗАБОРОНА ЗМІНИ ЧУЖИХ ЗАВДАНЬ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_create(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.create_task(
            user_id=other_user_id,
            data=TaskCreate(
                plan_id=PLAN_ID,
                task_type="homework",
                title="Несанкціоноване завдання"
            )
        )

    environment["repository"].create_task.assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_update(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.update_task(
            user_id=other_user_id,
            task_id=TASK_ID,
            data=TaskUpdate(
                title="Несанкціонована зміна"
            )
        )

    environment["repository"].update_task.assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_shared_user_cannot_delete(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    with pytest.raises(NotFoundError):

        service.delete_task(
            user_id=other_user_id,
            task_id=TASK_ID
        )

    environment["repository"].delete_task.assert_not_called()
    environment["repository"].delete_task_sessions.assert_not_called()
    environment["repository"].delete_task_events.assert_not_called()


# ==========================================================
# 6. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "operation",
    ["list_tasks", "get_task"]
)
def test_auth_service_unavailable(
    environment,
    other_user_id,
    operation
):

    environment["set_role"]("viewer")

    environment["shared_access"].side_effect = (
        ServiceUnavailableError(
            "Access control service unavailable"
        )
    )

    with pytest.raises(ServiceUnavailableError):

        if operation == "list_tasks":

            service.list_tasks(
                user_id=other_user_id,
                pagination=PaginationParams(),
                plan_id=PLAN_ID,
                token=TOKEN
            )

        else:

            service.get_task(
                user_id=other_user_id,
                task_id=TASK_ID,
                token=TOKEN
            )

    environment["repository"].list_tasks.assert_not_called()
    environment["repository"].get_task.assert_not_called()