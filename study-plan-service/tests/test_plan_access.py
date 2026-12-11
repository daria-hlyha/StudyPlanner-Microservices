"""
Модульне тестування сервісу перевірки
прав доступу до навчальних планів.
"""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from acl_client import AccessPermissions, SharedPlanAccess

from exceptions import (
    NotFoundError,
    ForbiddenError,
    ServiceUnavailableError
)

from services.plan_access import (
    PlanAccess,
    get_plan_access,
    require_plan_view,
    require_plan_comment,
    require_plan_edit,
    resolve_read_context,
    require_resource_view
)


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

OWNER = AccessPermissions(
    has_access=True,
    role="owner",
    can_view=True,
    can_comment=True,
    can_edit=True
)

VIEWER = AccessPermissions(
    has_access=True,
    role="viewer",
    can_view=True,
    can_comment=False,
    can_edit=False
)

COMMENTER = AccessPermissions(
    has_access=True,
    role="commenter",
    can_view=True,
    can_comment=True,
    can_edit=False
)

NO_ACCESS = AccessPermissions(
    has_access=False,
    role=None,
    can_view=False,
    can_comment=False,
    can_edit=False
)


@pytest.fixture
def plan_id():
    return uuid4()


@pytest.fixture
def connection():
    return MagicMock()


@pytest.fixture
def mock_repository(
    monkeypatch,
    test_user_id
):
    """Імітація отримання власника плану з PostgreSQL."""

    repository = MagicMock(
        return_value=test_user_id
    )

    monkeypatch.setattr(
        "services.plan_access.repository.get_plan_owner_id",
        repository
    )

    return repository


@pytest.fixture
def mock_acl(monkeypatch, plan_id, test_user_id, other_user_id):
    """Імітація відповіді Auth Service."""

    acl = MagicMock(
        return_value=VIEWER
    )

    monkeypatch.setattr(
        "services.plan_access.check_resource_access",
        acl
    )

    def list_grants(token, user_id):
        role = acl.return_value.role
        if role not in ("viewer", "commenter"):
            role = "viewer"
        return [SharedPlanAccess(
            access_id=uuid4(), resource_id=plan_id,
            owner_id=test_user_id, user_id=other_user_id,
            role=role
        )]

    monkeypatch.setattr(
        "services.plan_access.list_shared_plan_access",
        MagicMock(side_effect=list_grants)
    )
    return acl


# ==========================================================
# 2. ОТРИМАННЯ ПРАВ ДОСТУПУ
# ==========================================================

@pytest.mark.parametrize(
    "permissions",
    [VIEWER, COMMENTER, NO_ACCESS]
)
def test_get_plan_access(
    permissions,
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Коректне формування інформації про доступ."""

    mock_acl.return_value = permissions

    if permissions == NO_ACCESS:
        with pytest.raises(NotFoundError):
            get_plan_access(connection, other_user_id, plan_id, token="test-token")
        mock_acl.assert_called_once()
        return

    result = get_plan_access(
        connection=connection,
        user_id=other_user_id,
        plan_id=plan_id,
        token="test-token"
    )

    assert result == PlanAccess(
        plan_id=plan_id,
        user_id=other_user_id,
        owner_id=test_user_id,
        permissions=permissions
    )


def test_actual_owner_id(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Використання фактичного власника з бази даних."""

    get_plan_access(
        connection=connection,
        user_id=other_user_id,
        plan_id=plan_id,
        token="test-token"
    )

    mock_repository.assert_called_once_with(
        connection=connection,
        plan_id=plan_id
    )

    mock_acl.assert_called_once_with(
        resource_id=plan_id,
        user_id=other_user_id,
        owner_id=test_user_id
    )


def test_plan_not_found(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Відсутній план не передається на перевірку ACL."""

    mock_repository.return_value = None

    with pytest.raises(NotFoundError):
        get_plan_access(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )

    mock_acl.assert_not_called()


# ==========================================================
# 3. ПРАВА ВЛАСНИКА
# ==========================================================

@pytest.mark.parametrize(
    "check_function",
    [
        require_plan_view,
        require_plan_comment,
        require_plan_edit
    ]
)
def test_owner_access(
    check_function,
    connection,
    plan_id,
    test_user_id,
    mock_repository,
    mock_acl
):
    """Власник може виконувати всі дозволені операції."""

    mock_acl.return_value = OWNER

    result = check_function(
        connection=connection,
        user_id=test_user_id,
        plan_id=plan_id
    )

    assert result.owner_id == test_user_id
    assert result.permissions.role == "owner"


# ==========================================================
# 4. ПРАВА VIEWER
# ==========================================================

def test_viewer_can_view(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Viewer може переглядати навчальний план."""

    mock_acl.return_value = VIEWER

    result = require_plan_view(
        connection=connection,
        user_id=other_user_id,
        plan_id=plan_id,
        token="test-token"
    )

    assert result.permissions.can_view is True


@pytest.mark.parametrize(
    "check_function",
    [
        require_plan_comment,
        require_plan_edit
    ]
)
def test_viewer_forbidden(
    check_function,
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Viewer не може коментувати або редагувати."""

    mock_acl.return_value = VIEWER

    with pytest.raises(ForbiddenError):
        check_function(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


# ==========================================================
# 5. ПРАВА COMMENTER
# ==========================================================

@pytest.mark.parametrize(
    "check_function",
    [
        require_plan_view,
        require_plan_comment
    ]
)
def test_commenter_allowed(
    check_function,
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Commenter може переглядати та коментувати."""

    mock_acl.return_value = COMMENTER

    result = check_function(
        connection=connection,
        user_id=other_user_id,
        plan_id=plan_id,
        token="test-token"
    )

    assert result.permissions.role == "commenter"
    assert result.permissions.can_comment is True


def test_commenter_cannot_edit(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Commenter не може редагувати навчальний план."""

    mock_acl.return_value = COMMENTER

    with pytest.raises(ForbiddenError):
        require_plan_edit(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


# ==========================================================
# 6. КОРИСТУВАЧ БЕЗ ДОСТУПУ
# ==========================================================

@pytest.mark.parametrize(
    "check_function",
    [
        require_plan_view,
        require_plan_comment,
        require_plan_edit
    ]
)
def test_no_access(
    check_function,
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """Сторонньому користувачу не розкривається план."""

    mock_acl.return_value = NO_ACCESS

    with pytest.raises(NotFoundError):
        check_function(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


# ==========================================================
# 7. ДОДАТКОВІ ПЕРЕВІРКИ БЕЗПЕКИ
# ==========================================================

def test_non_owner_cannot_edit(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """
    Сторонній користувач не може редагувати план,
    навіть якщо отримано некоректний дозвіл owner.
    """

    mock_acl.return_value = OWNER

    with pytest.raises(NotFoundError):
        require_plan_edit(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


def test_owner_without_edit_permission(
    connection,
    plan_id,
    test_user_id,
    mock_repository,
    mock_acl
):
    """Для редагування потрібен також дозвіл can_edit."""

    mock_acl.return_value = AccessPermissions(
        has_access=True,
        role="owner",
        can_view=True,
        can_comment=True,
        can_edit=False
    )

    with pytest.raises(ForbiddenError):
        require_plan_edit(
            connection=connection,
            user_id=test_user_id,
            plan_id=plan_id
        )


# ==========================================================
# 8. НЕДОСТУПНІСТЬ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "check_function",
    [
        get_plan_access,
        require_plan_view,
        require_plan_comment,
        require_plan_edit
    ]
)
def test_auth_service_unavailable(
    check_function,
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):
    """При недоступності ACL доступ не надається."""

    mock_acl.side_effect = ServiceUnavailableError(
        "Access control service unavailable"
    )

    with pytest.raises(ServiceUnavailableError):
        check_function(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


# 9. Додаткові перевірки фактичного власника та JWT
@pytest.mark.parametrize("field", ["owner_id", "user_id", "resource_id", "role"])
def test_invalid_grant(field, monkeypatch, connection, plan_id,
                       test_user_id, other_user_id, mock_repository, mock_acl):
    from dataclasses import replace

    grant = SharedPlanAccess(uuid4(), plan_id, test_user_id, other_user_id, "viewer")
    grant = replace(grant, **{field: "owner" if field == "role" else uuid4()})
    monkeypatch.setattr("services.plan_access.list_shared_plan_access", MagicMock(return_value=[grant]))
    with pytest.raises(NotFoundError):
        require_plan_view(connection, other_user_id, plan_id, token="test-token")
    mock_acl.assert_not_called()


def test_missing_token(connection, plan_id, other_user_id, mock_repository, mock_acl):
    with pytest.raises(NotFoundError):
        require_plan_view(connection, other_user_id, plan_id)
    mock_acl.assert_not_called()


def test_no_grant(monkeypatch, connection, plan_id, other_user_id, mock_repository, mock_acl):
    monkeypatch.setattr("services.plan_access.list_shared_plan_access", MagicMock(return_value=[]))
    with pytest.raises(NotFoundError):
        require_plan_view(connection, other_user_id, plan_id, token="test-token")
    mock_acl.assert_not_called()


def test_grant_role_mismatch(monkeypatch, connection, plan_id, test_user_id,
                             other_user_id, mock_repository, mock_acl):
    grant = SharedPlanAccess(uuid4(), plan_id, test_user_id, other_user_id, "commenter")
    monkeypatch.setattr("services.plan_access.list_shared_plan_access", MagicMock(return_value=[grant]))
    with pytest.raises(NotFoundError):
        require_plan_view(connection, other_user_id, plan_id, token="test-token")
    mock_acl.assert_called_once()


def test_grant_service_unavailable(monkeypatch, connection, plan_id, other_user_id,
                                   mock_repository, mock_acl):
    monkeypatch.setattr("services.plan_access.list_shared_plan_access",
                        MagicMock(side_effect=ServiceUnavailableError("ACL unavailable")))
    with pytest.raises(ServiceUnavailableError):
        require_plan_view(connection, other_user_id, plan_id, token="test-token")
    mock_acl.assert_not_called()


# ==========================================================
# ДОПОМІЖНІ ФУНКЦІЇ ACL ПОВ'ЯЗАНИХ РЕСУРСІВ
# ==========================================================

@pytest.fixture
def context_repositories(
    monkeypatch,
    plan_id,
    test_user_id
):

    modules = MagicMock()
    tasks = MagicMock()

    modules.get_module_plan_id.return_value = plan_id

    tasks.get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": plan_id
    }

    monkeypatch.setattr(
        "services.plan_access.modules_repository",
        modules
    )

    monkeypatch.setattr(
        "services.plan_access.tasks_repository",
        tasks
    )

    return {
        "modules": modules,
        "tasks": tasks
    }


# ==========================================================
# 1. ВИЗНАЧЕННЯ КОНТЕКСТУ СПИСКУ РЕСУРСІВ
# ==========================================================

def test_resolve_without_filters(
    connection,
    test_user_id,
    context_repositories
):

    result = resolve_read_context(
        connection=connection,
        user_id=test_user_id
    )

    assert result == (test_user_id, None)

    context_repositories[
        "modules"
    ].get_module_plan_id.assert_not_called()

    context_repositories[
        "tasks"
    ].get_task_context.assert_not_called()


@pytest.mark.parametrize(
    "source",
    ["plan", "module", "task", "combined"]
)
@pytest.mark.parametrize(
    "permissions",
    [VIEWER, COMMENTER]
)
def test_resolve_shared_context(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl,
    context_repositories,
    source,
    permissions
):

    mock_acl.return_value = permissions

    filters = {}

    if source in ("plan", "combined"):
        filters["plan_id"] = plan_id

    if source in ("module", "combined"):
        filters["module_id"] = uuid4()

    if source in ("task", "combined"):
        filters["task_id"] = uuid4()

    result = resolve_read_context(
        connection=connection,
        user_id=other_user_id,
        token="test-token",
        **filters
    )

    assert result == (
        test_user_id,
        plan_id
    )


@pytest.mark.parametrize(
    "resource",
    ["module", "task"]
)
def test_resolve_missing_resource(
    connection,
    test_user_id,
    context_repositories,
    resource
):

    if resource == "module":

        context_repositories[
            "modules"
        ].get_module_plan_id.return_value = None

        filters = {"module_id": uuid4()}

    else:

        context_repositories[
            "tasks"
        ].get_task_context.return_value = None

        filters = {"task_id": uuid4()}

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=test_user_id,
            **filters
        )


def test_resolve_module_plan_mismatch(
    connection,
    test_user_id,
    context_repositories
):

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=test_user_id,
            plan_id=uuid4(),
            module_id=uuid4()
        )


def test_resolve_task_plan_mismatch(
    connection,
    test_user_id,
    context_repositories
):

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=test_user_id,
            plan_id=uuid4(),
            task_id=uuid4()
        )


def test_resolve_module_task_mismatch(
    connection,
    test_user_id,
    context_repositories
):

    context_repositories[
        "modules"
    ].get_module_plan_id.return_value = uuid4()

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=test_user_id,
            module_id=uuid4(),
            task_id=uuid4()
        )


def test_resolve_task_owner_mismatch(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl,
    context_repositories
):

    context_repositories[
        "tasks"
    ].get_task_context.return_value = {
        "user_id": uuid4(),
        "plan_id": plan_id
    }

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=other_user_id,
            task_id=uuid4(),
            token="test-token"
        )


def test_resolve_personal_task_owner(
    connection,
    test_user_id,
    context_repositories
):

    context_repositories[
        "tasks"
    ].get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": None
    }

    result = resolve_read_context(
        connection=connection,
        user_id=test_user_id,
        task_id=uuid4()
    )

    assert result == (
        test_user_id,
        None
    )


def test_resolve_foreign_personal_task_denied(
    connection,
    test_user_id,
    other_user_id,
    context_repositories
):

    context_repositories[
        "tasks"
    ].get_task_context.return_value = {
        "user_id": test_user_id,
        "plan_id": None
    }

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=other_user_id,
            task_id=uuid4(),
            token="test-token"
        )


def test_resolve_without_permission(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    mock_acl.return_value = NO_ACCESS

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id,
            token="test-token"
        )


def test_resolve_without_token(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    with pytest.raises(NotFoundError):

        resolve_read_context(
            connection=connection,
            user_id=other_user_id,
            plan_id=plan_id
        )

    mock_acl.assert_not_called()


# ==========================================================
# 2. ПЕРЕВІРКА ОКРЕМОГО РЕСУРСУ
# ==========================================================

@pytest.mark.parametrize(
    "has_plan",
    [True, False]
)
def test_resource_owner_allowed(
    connection,
    plan_id,
    test_user_id,
    mock_acl,
    has_plan
):

    result = require_resource_view(
        connection=connection,
        user_id=test_user_id,
        context={
            "user_id": test_user_id,
            "plan_id": plan_id if has_plan else None
        },
        not_found_message="Resource not found"
    )

    assert result == test_user_id

    mock_acl.assert_not_called()


@pytest.mark.parametrize(
    "permissions",
    [VIEWER, COMMENTER]
)
def test_shared_resource_allowed(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl,
    permissions
):

    mock_acl.return_value = permissions

    result = require_resource_view(
        connection=connection,
        user_id=other_user_id,
        context={
            "user_id": test_user_id,
            "plan_id": plan_id
        },
        not_found_message="Resource not found",
        token="test-token"
    )

    assert result == test_user_id


def test_resource_missing(
    connection,
    test_user_id
):

    with pytest.raises(
        NotFoundError,
        match="Resource not found"
    ):

        require_resource_view(
            connection=connection,
            user_id=test_user_id,
            context=None,
            not_found_message="Resource not found"
        )


def test_foreign_personal_resource_denied(
    connection,
    test_user_id,
    other_user_id,
    mock_acl
):

    with pytest.raises(NotFoundError):

        require_resource_view(
            connection=connection,
            user_id=other_user_id,
            context={
                "user_id": test_user_id,
                "plan_id": None
            },
            not_found_message="Resource not found",
            token="test-token"
        )

    mock_acl.assert_not_called()


def test_resource_owner_mismatch(
    connection,
    plan_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    with pytest.raises(NotFoundError):

        require_resource_view(
            connection=connection,
            user_id=other_user_id,
            context={
                "user_id": uuid4(),
                "plan_id": plan_id
            },
            not_found_message="Resource not found",
            token="test-token"
        )


def test_resource_without_permission(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    mock_acl.return_value = NO_ACCESS

    with pytest.raises(NotFoundError):

        require_resource_view(
            connection=connection,
            user_id=other_user_id,
            context={
                "user_id": test_user_id,
                "plan_id": plan_id
            },
            not_found_message="Resource not found",
            token="test-token"
        )


def test_shared_resource_without_token(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    with pytest.raises(NotFoundError):

        require_resource_view(
            connection=connection,
            user_id=other_user_id,
            context={
                "user_id": test_user_id,
                "plan_id": plan_id
            },
            not_found_message="Resource not found"
        )


def test_resource_auth_unavailable(
    connection,
    plan_id,
    test_user_id,
    other_user_id,
    mock_repository,
    mock_acl
):

    mock_acl.side_effect = (
        ServiceUnavailableError(
            "Access control service unavailable"
        )
    )

    with pytest.raises(ServiceUnavailableError):

        require_resource_view(
            connection=connection,
            user_id=other_user_id,
            context={
                "user_id": test_user_id,
                "plan_id": plan_id
            },
            not_found_message="Resource not found",
            token="test-token"
        )
