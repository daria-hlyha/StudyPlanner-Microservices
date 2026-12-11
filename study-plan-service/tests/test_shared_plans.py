
"""
Тестування бізнес-логіки отримання
спільних навчальних планів.
"""

from dataclasses import replace
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from acl_client import (
    SharedPlanAccess,
    AccessPermissions
)

from dependencies import PaginationParams

from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)

from services import plans as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

@pytest.fixture
def plan_record(other_user_id):

    timestamp = datetime(
        2026, 12, 11, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": uuid4(),
        "user_id": other_user_id,
        "plan_type": "academic",
        "title": "Навчальний план",
        "description": "Спільний план",
        "start_date": None,
        "end_date": None,
        "created_at": timestamp,
        "updated_at": timestamp
    }


@pytest.fixture
def grant(
    plan_record,
    test_user_id,
    other_user_id
):

    return SharedPlanAccess(
        access_id=uuid4(),
        resource_id=plan_record["id"],
        owner_id=other_user_id,
        user_id=test_user_id,
        role="viewer"
    )


@pytest.fixture
def mock_services(
    monkeypatch,
    plan_record,
    grant
):

    connection = MagicMock()

    connection.__enter__.return_value = connection

    repository = MagicMock()

    repository.get_plan_owner_id.return_value = (
        plan_record["user_id"]
    )

    repository.get_plan.return_value = plan_record

    shared_access = MagicMock(
        return_value=[grant]
    )

    access_check = MagicMock(
        return_value=AccessPermissions(
            has_access=True,
            role="viewer",
            can_view=True,
            can_comment=False,
            can_edit=False
        )
    )

    monkeypatch.setattr(
        "services.plans.get_connection",
        lambda: connection
    )

    monkeypatch.setattr(
        "services.plans.repository",
        repository
    )

    monkeypatch.setattr(
        "services.plans.list_shared_plan_access",
        shared_access
    )

    monkeypatch.setattr(
        "services.plans.check_resource_access",
        access_check
    )

    return (
        connection,
        repository,
        shared_access,
        access_check
    )


@pytest.fixture
def load_plans(test_user_id):

    def load(
        limit=50,
        offset=0,
        search=None,
        plan_type=None
    ):

        return service.list_shared_plans(
            user_id=test_user_id,
            token="test-token",
            pagination=PaginationParams(
                limit=limit,
                offset=offset
            ),
            search=search,
            plan_type=plan_type
        )

    return load


# ==========================================================
# 2. КОРЕКТНЕ ОТРИМАННЯ СПІЛЬНИХ ПЛАНІВ
# ==========================================================

def test_empty_shared_plans(
    mock_services,
    load_plans
):

    _, repository, shared_access, access_check = (
        mock_services
    )

    shared_access.return_value = []

    result = load_plans()

    assert result.items == []
    assert result.total == 0

    repository.get_plan.assert_not_called()
    access_check.assert_not_called()


def test_viewer_shared_plan(
    mock_services,
    load_plans,
    plan_record,
    grant,
    test_user_id
):

    connection, repository, shared_access, access_check = (
        mock_services
    )

    result = load_plans()

    assert result.total == 1
    assert len(result.items) == 1

    item = result.items[0]

    assert item.id == plan_record["id"]
    assert item.user_id == plan_record["user_id"]
    assert item.access_id == grant.access_id

    assert item.permissions.role == "viewer"
    assert item.permissions.can_view is True
    assert item.permissions.can_comment is False
    assert item.permissions.can_edit is False

    shared_access.assert_called_once_with(
        token="test-token",
        user_id=test_user_id
    )

    access_check.assert_called_once_with(
        resource_id=grant.resource_id,
        user_id=test_user_id,
        owner_id=grant.owner_id
    )

    repository.get_plan.assert_called_once_with(
        connection=connection,
        user_id=grant.owner_id,
        plan_id=grant.resource_id
    )


def test_commenter_shared_plan(
    mock_services,
    load_plans,
    grant
):

    _, _, shared_access, access_check = (
        mock_services
    )

    shared_access.return_value = [
        replace(grant, role="commenter")
    ]

    access_check.return_value = AccessPermissions(
        has_access=True,
        role="commenter",
        can_view=True,
        can_comment=True,
        can_edit=False
    )

    result = load_plans()

    assert result.total == 1

    permissions = result.items[0].permissions

    assert permissions.role == "commenter"
    assert permissions.can_view is True
    assert permissions.can_comment is True
    assert permissions.can_edit is False


# ==========================================================
# 3. ПЕРЕВІРКИ БЕЗПЕКИ
# ==========================================================

def test_deleted_plan(
    mock_services,
    load_plans
):

    _, repository, _, access_check = mock_services

    repository.get_plan_owner_id.return_value = None

    result = load_plans()

    assert result.total == 0

    access_check.assert_not_called()
    repository.get_plan.assert_not_called()


def test_fake_owner_grant(
    mock_services,
    load_plans,
    grant
):

    _, repository, shared_access, access_check = (
        mock_services
    )

    shared_access.return_value = [
        replace(grant, owner_id=uuid4())
    ]

    result = load_plans()

    assert result.total == 0
    assert result.items == []

    access_check.assert_not_called()
    repository.get_plan.assert_not_called()


def test_own_plan_excluded(
    mock_services,
    load_plans,
    test_user_id
):

    _, repository, _, access_check = mock_services

    repository.get_plan_owner_id.return_value = (
        test_user_id
    )

    result = load_plans()

    assert result.total == 0

    access_check.assert_not_called()
    repository.get_plan.assert_not_called()


def test_revoked_access(
    mock_services,
    load_plans
):

    _, repository, _, access_check = mock_services

    access_check.return_value = AccessPermissions(
        has_access=False,
        role=None,
        can_view=False,
        can_comment=False,
        can_edit=False
    )

    result = load_plans()

    assert result.total == 0

    repository.get_plan.assert_not_called()


def test_role_mismatch(
    mock_services,
    load_plans
):

    _, repository, _, access_check = mock_services

    access_check.return_value = AccessPermissions(
        has_access=True,
        role="commenter",
        can_view=True,
        can_comment=True,
        can_edit=False
    )

    result = load_plans()

    assert result.total == 0

    repository.get_plan.assert_not_called()


def test_plan_disappeared(
    mock_services,
    load_plans
):

    _, repository, _, _ = mock_services

    repository.get_plan.return_value = None

    result = load_plans()

    assert result.total == 0
    assert result.items == []


# ==========================================================
# 4. ФІЛЬТРАЦІЯ
# ==========================================================

@pytest.mark.parametrize(
    "search,expected_total",
    [
        ("Навчальний", 1),
        ("НАВЧАЛЬНИЙ", 1),
        ("план", 1),
        ("Неіснуюча назва", 0),
        (None, 1)
    ]
)
def test_search_filter(
    search,
    expected_total,
    mock_services,
    load_plans
):

    result = load_plans(
        search=search
    )

    assert result.total == expected_total


@pytest.mark.parametrize(
    "plan_type,expected_total",
    [
        ("academic", 1),
        ("personal", 0),
        (None, 1)
    ]
)
def test_plan_type_filter(
    plan_type,
    expected_total,
    mock_services,
    load_plans
):

    result = load_plans(
        plan_type=plan_type
    )

    assert result.total == expected_total


# ==========================================================
# 5. СОРТУВАННЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_sorting(
    mock_services,
    load_plans,
    plan_record,
    grant
):

    _, repository, shared_access, _ = mock_services

    second_plan = {
        **plan_record,
        "id": uuid4(),
        "title": "Новіший навчальний план",
        "created_at": datetime(
            2026, 12, 12, 12, 0,
            tzinfo=timezone.utc
        )
    }

    second_grant = replace(
        grant,
        access_id=uuid4(),
        resource_id=second_plan["id"]
    )

    shared_access.return_value = [
        grant,
        second_grant
    ]

    repository.get_plan.side_effect = [
        plan_record,
        second_plan
    ]

    result = load_plans()

    assert result.total == 2

    assert result.items[0].id == second_plan["id"]

    assert result.items[1].id == plan_record["id"]


@pytest.mark.parametrize(
    "offset,expected_count",
    [
        (0, 1),
        (1, 0),
        (10, 0)
    ]
)
def test_pagination(
    offset,
    expected_count,
    mock_services,
    load_plans
):

    result = load_plans(
        limit=1,
        offset=offset
    )

    assert result.total == 1
    assert len(result.items) == expected_count
    assert result.limit == 1
    assert result.offset == offset


def test_pagination_after_access_filter(
    mock_services,
    load_plans,
    grant
):

    _, repository, shared_access, access_check = (
        mock_services
    )

    fake_grant = replace(
        grant,
        access_id=uuid4(),
        resource_id=uuid4(),
        owner_id=uuid4()
    )

    shared_access.return_value = [
        fake_grant,
        grant
    ]

    result = load_plans(limit=1)

    assert result.total == 1
    assert len(result.items) == 1

    assert result.items[0].id == grant.resource_id

    assert access_check.call_count == 1
    assert repository.get_plan.call_count == 1


# ==========================================================
# 6. ОБРОБКА ПОМИЛОК AUTH SERVICE
# ==========================================================

def test_shared_access_unavailable(
    mock_services,
    load_plans
):

    _, repository, shared_access, access_check = (
        mock_services
    )

    shared_access.side_effect = ServiceUnavailableError(
        "Access control service unavailable"
    )

    with pytest.raises(ServiceUnavailableError):

        load_plans()

    repository.get_plan_owner_id.assert_not_called()
    access_check.assert_not_called()


def test_access_check_unavailable(
    mock_services,
    load_plans
):

    _, repository, _, access_check = mock_services

    access_check.side_effect = ServiceUnavailableError(
        "Access control service unavailable"
    )

    with pytest.raises(ServiceUnavailableError):

        load_plans()

    repository.get_plan.assert_not_called()


def test_unauthorized_shared_access(
    mock_services,
    load_plans
):

    _, repository, shared_access, access_check = (
        mock_services
    )

    shared_access.side_effect = UnauthorizedError()

    with pytest.raises(UnauthorizedError):

        load_plans()

    repository.get_plan_owner_id.assert_not_called()
    access_check.assert_not_called()
