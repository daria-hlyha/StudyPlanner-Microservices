
"""
Тестування REST API спільних навчальних планів
Study Plan Service.
"""

from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest

from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

SHARED_PLANS_PATH = "/plans/shared"


@pytest.fixture
def shared_plan_record(other_user_id):

    timestamp = datetime(
        2026, 12, 11, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": uuid4(),
        "user_id": other_user_id,
        "plan_type": "academic",
        "title": "Спільний навчальний план",
        "description": "Тестовий план",
        "start_date": None,
        "end_date": None,
        "created_at": timestamp,
        "updated_at": timestamp,
        "access_id": uuid4(),
        "permissions": {
            "role": "viewer",
            "can_view": True,
            "can_comment": False,
            "can_edit": False
        }
    }


# ==========================================================
# 2. ОТРИМАННЯ СПИСКУ СПІЛЬНИХ ПЛАНІВ
# ==========================================================

def test_shared_plans_success(
    authenticated_client,
    shared_plan_record,
    test_user_id
):

    result = {
        "items": [shared_plan_record],
        "total": 1,
        "limit": 50,
        "offset": 0
    }

    with patch(
        "services.plans.list_shared_plans",
        return_value=result
    ) as operation:

        response = authenticated_client.get(
            SHARED_PLANS_PATH,
            headers={
                "Authorization": "Bearer test-token"
            }
        )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == str(
        shared_plan_record["id"]
    )

    assert item["permissions"]["role"] == "viewer"
    assert item["permissions"]["can_view"] is True
    assert item["permissions"]["can_comment"] is False
    assert item["permissions"]["can_edit"] is False

    operation.assert_called_once()

    assert operation.call_args.kwargs["user_id"] == (
        test_user_id
    )

    assert operation.call_args.kwargs["token"] == (
        "test-token"
    )


def test_empty_shared_plans(
    authenticated_client
):

    result = {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0
    }

    with patch(
        "services.plans.list_shared_plans",
        return_value=result
    ):

        response = authenticated_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 200
    assert response.json() == result


def test_commenter_permissions(
    authenticated_client,
    shared_plan_record
):

    shared_plan_record["permissions"] = {
        "role": "commenter",
        "can_view": True,
        "can_comment": True,
        "can_edit": False
    }

    result = {
        "items": [shared_plan_record],
        "total": 1,
        "limit": 50,
        "offset": 0
    }

    with patch(
        "services.plans.list_shared_plans",
        return_value=result
    ):

        response = authenticated_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 200

    permissions = (
        response.json()["items"][0]["permissions"]
    )

    assert permissions["role"] == "commenter"
    assert permissions["can_comment"] is True
    assert permissions["can_edit"] is False


# ==========================================================
# 3. ФІЛЬТРАЦІЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_shared_plans_filters(
    authenticated_client
):

    result = {
        "items": [],
        "total": 0,
        "limit": 10,
        "offset": 5
    }

    with patch(
        "services.plans.list_shared_plans",
        return_value=result
    ) as operation:

        response = authenticated_client.get(
            SHARED_PLANS_PATH,
            params={
                "search": "Навчальний",
                "plan_type": "academic",
                "limit": 10,
                "offset": 5
            }
        )

    assert response.status_code == 200

    arguments = operation.call_args.kwargs

    assert arguments["search"] == "Навчальний"
    assert arguments["plan_type"] == "academic"

    assert arguments["pagination"].limit == 10
    assert arguments["pagination"].offset == 5


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"search": ""},
        {"search": "A" * 256},
        {"plan_type": "unknown"}
    ]
)
def test_invalid_shared_plans_filters(
    authenticated_client,
    params
):

    with patch(
        "services.plans.list_shared_plans"
    ) as operation:

        response = authenticated_client.get(
            SHARED_PLANS_PATH,
            params=params
        )

    assert response.status_code == 422

    operation.assert_not_called()


# ==========================================================
# 4. АВТЕНТИФІКАЦІЯ ТА ОБРОБКА ПОМИЛОК
# ==========================================================

def test_shared_plans_requires_authentication(
    api_client
):

    with patch(
        "services.plans.list_shared_plans"
    ) as operation:

        response = api_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 401

    operation.assert_not_called()


def test_shared_plans_invalid_token(
    api_client
):

    with patch(
        "services.plans.list_shared_plans"
    ) as operation:

        response = api_client.get(
            SHARED_PLANS_PATH,
            headers={
                "Authorization": "Bearer invalid-token"
            }
        )

    assert response.status_code == 401

    operation.assert_not_called()


def test_shared_plans_auth_unavailable(
    authenticated_client
):

    with patch(
        "services.plans.list_shared_plans",
        side_effect=ServiceUnavailableError(
            "Access control service unavailable"
        )
    ):

        response = authenticated_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 503


def test_shared_plans_unauthorized(
    authenticated_client
):

    with patch(
        "services.plans.list_shared_plans",
        side_effect=UnauthorizedError()
    ):

        response = authenticated_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 401


# ==========================================================
# 5. ПОРЯДОК МАРШРУТІВ ТА OPENAPI
# ==========================================================

def test_shared_plans_route_order(
    authenticated_client
):

    result = {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0
    }

    with (
        patch(
            "services.plans.list_shared_plans",
            return_value=result
        ) as shared_operation,

        patch(
            "services.plans.get_plan"
        ) as single_operation
    ):

        response = authenticated_client.get(
            SHARED_PLANS_PATH
        )

    assert response.status_code == 200

    shared_operation.assert_called_once()
    single_operation.assert_not_called()


def test_shared_plans_openapi(test_app):

    paths = test_app.openapi()["paths"]

    assert SHARED_PLANS_PATH in paths

    operation = paths[SHARED_PLANS_PATH]["get"]

    assert operation["tags"] == ["Plans"]
    assert operation.get("security")

    assert "200" in operation["responses"]
    assert "401" in operation["responses"]
    assert "503" in operation["responses"]
