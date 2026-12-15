
"""
Тестування спільного доступу до навчальних
сесій та важливих подій.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from acl_client import AccessPermissions, SharedPlanAccess

from dependencies import PaginationParams

from exceptions import (
    NotFoundError,
    ServiceUnavailableError
)

from schemas.sessions import SessionCreate, SessionUpdate
from schemas.events import EventCreate, EventUpdate

from services import sessions, events


TOKEN = "test-token"

PLAN_ID = uuid4()
SUBJECT_ID = uuid4()
MODULE_ID = uuid4()
TASK_ID = uuid4()
RESOURCE_ID = uuid4()
CLASS_ID = uuid4()

START = datetime(
    2026, 12, 15, 16, 0,
    tzinfo=timezone.utc
)

END = datetime(
    2026, 12, 15, 17, 30,
    tzinfo=timezone.utc
)


# ==========================================================
# 1. СПІЛЬНЕ ТЕСТОВЕ СЕРЕДОВИЩЕ
# ==========================================================

@pytest.fixture(params=["session", "event"])
def environment(
    request,
    monkeypatch,
    test_user_id,
    other_user_id
):

    kind = request.param

    service = (
        sessions if kind == "session" else events
    )

    module_path = f"services.{kind}s"

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    monkeypatch.setattr(
        f"{module_path}.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        f"{module_path}.write_transaction",
        lambda user_id: connection
    )

    # Навчальні плани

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
        f"{module_path}.plans_repository",
        plans
    )

    monkeypatch.setattr(
        "services.plan_access.repository",
        plans
    )

    # Навчальні модулі

    modules = MagicMock()

    modules.get_module_plan_id.return_value = PLAN_ID

    monkeypatch.setattr(
        "services.plan_access.modules_repository",
        modules
    )

    # Навчальні завдання

    tasks = MagicMock()

    tasks.get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": PLAN_ID
    }

    tasks.get_task.side_effect = (
        lambda connection, user_id, task_id:
        {
            "id": TASK_ID,
            "user_id": test_user_id,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
        if user_id == test_user_id
        and task_id == TASK_ID
        else None
    )

    monkeypatch.setattr(
        f"{module_path}.tasks_repository",
        tasks
    )

    monkeypatch.setattr(
        "services.plan_access.tasks_repository",
        tasks
    )

    # Навчальні дисципліни

    subjects = MagicMock()

    subjects.get_subject.return_value = {
        "id": SUBJECT_ID,
        "user_id": test_user_id
    }

    links = MagicMock()
    links.plan_subject_exists.return_value = True

    monkeypatch.setattr(
        f"{module_path}.subjects_repository",
        subjects
    )

    monkeypatch.setattr(
        f"{module_path}.plan_subjects_repository",
        links
    )

    # Основний навчальний ресурс

    record = {
        "id": RESOURCE_ID,
        "user_id": test_user_id,
        "plan_id": PLAN_ID,
        "subject_id": SUBJECT_ID,
        "task_id": TASK_ID,
        "title": "Спільний навчальний ресурс",
        "description": None,
        "start_at": START,
        "end_at": END,
        "created_at": START,
        "updated_at": START,
        "direct_links": {
            "plan_id": None,
            "subject_id": None,
            "task_id": str(TASK_ID)
        }
    }

    if kind == "session":

        record["session_type"] = "self_study"

    else:

        record.update({
            "class_id": None,
            "event_type": "defense",
            "event_date": None,
            "event_url": None
        })

        record["direct_links"]["class_id"] = None

    repository = MagicMock()

    context_mock = getattr(
        repository,
        f"get_{kind}_context"
    )

    context_mock.return_value = {
        "user_id": test_user_id,
        "plan_id": PLAN_ID
    }

    def get_owned_resource(
        connection,
        user_id,
        **kwargs
    ):

        if (
            user_id == test_user_id
            and kwargs.get(f"{kind}_id") == RESOURCE_ID
        ):
            return record

        return None

    get_mock = getattr(
        repository,
        f"get_{kind}"
    )

    get_mock.side_effect = get_owned_resource

    def list_owned_resources(
        connection,
        user_id,
        **kwargs
    ):

        if (
            user_id == test_user_id
            and kwargs.get("plan_id") in (None, PLAN_ID)
        ):
            return [record], 1

        return [], 0

    list_mock = getattr(
        repository,
        f"list_{kind}s"
    )

    list_mock.side_effect = list_owned_resources

    delete_mock = getattr(
        repository,
        f"delete_{kind}"
    )

    delete_mock.return_value = False

    monkeypatch.setattr(
        f"{module_path}.repository",
        repository
    )

    # Імітація Auth Service

    grants = MagicMock(return_value=[])
    acl = MagicMock()

    monkeypatch.setattr(
        "services.plan_access.list_shared_plan_access",
        grants
    )

    monkeypatch.setattr(
        "services.plan_access.check_resource_access",
        acl
    )

    def set_role(role):

        grants.return_value = []

        if role in ("viewer", "commenter"):

            grants.return_value = [
                SharedPlanAccess(
                    access_id=uuid4(),
                    resource_id=PLAN_ID,
                    owner_id=test_user_id,
                    user_id=other_user_id,
                    role=role
                )
            ]

        acl.return_value = AccessPermissions(
            has_access=role is not None,
            role=role,
            can_view=role is not None,
            can_comment=role in ("owner", "commenter"),
            can_edit=role == "owner"
        )

    def list_items(user_id, **kwargs):

        return getattr(
            service,
            f"list_{kind}s"
        )(
            user_id=user_id,
            pagination=PaginationParams(),
            **kwargs
        )

    def get_item(user_id, **kwargs):

        return getattr(
            service,
            f"get_{kind}"
        )(
            user_id=user_id,
            **{f"{kind}_id": RESOURCE_ID},
            **kwargs
        )

    return {
        "kind": kind,
        "service": service,
        "connection": connection,
        "repository": repository,
        "record": record,
        "context": context_mock,
        "get_mock": get_mock,
        "list_mock": list_mock,
        "links": links,
        "subjects": subjects,
        "grants": grants,
        "acl": acl,
        "set_role": set_role,
        "list_items": list_items,
        "get_item": get_item
    }


# ==========================================================
# 2. ДОЗВОЛЕНИЙ ПЕРЕГЛЯД
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_list_allowed(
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

    result = environment["list_items"](
        user_id,
        plan_id=PLAN_ID,
        token=TOKEN
    )

    assert result.total == 1
    assert result.items[0].id == RESOURCE_ID

    arguments = (
        environment["list_mock"].call_args.kwargs
    )

    assert arguments["user_id"] == test_user_id
    assert arguments["plan_id"] == PLAN_ID


@pytest.mark.parametrize(
    "role",
    ["owner", "viewer", "commenter"]
)
def test_get_allowed(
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

    result = environment["get_item"](
        user_id,
        token=TOKEN
    )

    assert result.id == RESOURCE_ID

    environment["get_mock"].assert_called_once_with(
        connection=environment["connection"],
        user_id=test_user_id,
        **{f'{environment["kind"]}_id': RESOURCE_ID}
    )


@pytest.mark.parametrize(
    "source",
    ["task", "module"]
)
def test_inherited_context(
    environment,
    test_user_id,
    other_user_id,
    source
):

    environment["set_role"]("viewer")

    filters = (
        {"task_id": TASK_ID}
        if source == "task"
        else {"module_id": MODULE_ID}
    )

    result = environment["list_items"](
        other_user_id,
        token=TOKEN,
        **filters
    )

    assert result.total == 1

    arguments = (
        environment["list_mock"].call_args.kwargs
    )

    assert arguments["user_id"] == test_user_id
    assert arguments["plan_id"] == PLAN_ID


# ==========================================================
# 3. ЗАБОРОНА НЕСАНКЦІОНОВАНОГО ДОСТУПУ
# ==========================================================

def test_list_denied(
    environment,
    other_user_id
):

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        environment["list_items"](
            other_user_id,
            plan_id=PLAN_ID,
            token=TOKEN
        )

    environment["list_mock"].assert_not_called()


def test_get_denied(
    environment,
    other_user_id
):

    environment["set_role"](None)

    with pytest.raises(NotFoundError):

        environment["get_item"](
            other_user_id,
            token=TOKEN
        )

    environment["get_mock"].assert_not_called()


def test_personal_resource_denied(
    environment,
    test_user_id,
    other_user_id
):

    environment["set_role"]("viewer")

    environment["context"].return_value = {
        "user_id": test_user_id,
        "plan_id": None
    }

    with pytest.raises(NotFoundError):

        environment["get_item"](
            other_user_id,
            token=TOKEN
        )

    environment["grants"].assert_not_called()
    environment["get_mock"].assert_not_called()


def test_missing_resource(
    environment,
    other_user_id
):

    environment["context"].return_value = None

    with pytest.raises(NotFoundError):

        environment["get_item"](
            other_user_id,
            token=TOKEN
        )

    environment["get_mock"].assert_not_called()


def test_shared_resource_without_token(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        environment["get_item"](
            other_user_id
        )

    environment["get_mock"].assert_not_called()


# ==========================================================
# 4. ІЗОЛЯЦІЯ РЕСУРСІВ
# ==========================================================

def test_list_without_plan(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    result = environment["list_items"](
        other_user_id,
        token=TOKEN
    )

    assert result.total == 0

    arguments = (
        environment["list_mock"].call_args.kwargs
    )

    assert arguments["user_id"] == other_user_id
    assert arguments["plan_id"] is None

    environment["grants"].assert_not_called()


def test_unassigned_subject_denied(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    environment[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(NotFoundError):

        environment["list_items"](
            other_user_id,
            plan_id=PLAN_ID,
            subject_id=uuid4(),
            token=TOKEN
        )

    environment["subjects"].get_subject.assert_not_called()
    environment["list_mock"].assert_not_called()


def test_assigned_subject_allowed(
    environment,
    test_user_id,
    other_user_id
):

    environment["set_role"]("commenter")

    result = environment["list_items"](
        other_user_id,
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


def test_another_plan_denied(
    environment,
    other_user_id
):

    environment["set_role"]("viewer")

    with pytest.raises(NotFoundError):

        environment["list_items"](
            other_user_id,
            plan_id=uuid4(),
            token=TOKEN
        )

    environment["list_mock"].assert_not_called()


# ==========================================================
# 5. ЗАБОРОНА ЗМІНИ ЧУЖИХ РЕСУРСІВ
# ==========================================================

@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_cannot_create(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    kind = environment["kind"]

    if kind == "session":

        data = SessionCreate(
            plan_id=PLAN_ID,
            session_type="self_study",
            title="Несанкціонована сесія",
            start_at=START,
            end_at=END
        )

    else:

        data = EventCreate(
            plan_id=PLAN_ID,
            event_type="defense",
            title="Несанкціонована подія",
            event_date=START.date()
        )

    with pytest.raises(NotFoundError):

        getattr(
            environment["service"],
            f"create_{kind}"
        )(
            user_id=other_user_id,
            data=data
        )

    getattr(
        environment["repository"],
        f"create_{kind}"
    ).assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_cannot_update(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    kind = environment["kind"]

    schema = (
        SessionUpdate
        if kind == "session"
        else EventUpdate
    )

    with pytest.raises(NotFoundError):

        getattr(
            environment["service"],
            f"update_{kind}"
        )(
            user_id=other_user_id,
            data=schema(title="Несанкціонована зміна"),
            **{f"{kind}_id": RESOURCE_ID}
        )

    getattr(
        environment["repository"],
        f"update_{kind}"
    ).assert_not_called()


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_cannot_delete(
    environment,
    other_user_id,
    role
):

    environment["set_role"](role)

    kind = environment["kind"]

    with pytest.raises(NotFoundError):

        getattr(
            environment["service"],
            f"delete_{kind}"
        )(
            user_id=other_user_id,
            **{f"{kind}_id": RESOURCE_ID}
        )

    getattr(
        environment["repository"],
        f"delete_{kind}"
    ).assert_called_once_with(
        connection=environment["connection"],
        user_id=other_user_id,
        **{f"{kind}_id": RESOURCE_ID}
    )


# ==========================================================
# 6. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "operation",
    ["list", "get"]
)
def test_auth_unavailable(
    environment,
    other_user_id,
    operation
):

    environment["set_role"]("viewer")

    environment["grants"].side_effect = (
        ServiceUnavailableError(
            "Access control service unavailable"
        )
    )

    with pytest.raises(ServiceUnavailableError):

        if operation == "list":

            environment["list_items"](
                other_user_id,
                plan_id=PLAN_ID,
                token=TOKEN
            )

        else:

            environment["get_item"](
                other_user_id,
                token=TOKEN
            )

    environment["get_mock"].assert_not_called()
    environment["list_mock"].assert_not_called()
