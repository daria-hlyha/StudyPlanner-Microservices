
"""
Інтеграційні тести JWT-автентифікації та авторизації
Study Plan Service.

Перевіряється повний цикл HTTP-запитів із тестовими
JWT та реальною базою даних PostgreSQL.

Залежність get_current_user_id не підміняється.
Імітується лише зовнішня перевірка через Auth Service.
"""
from time import time
from uuid import uuid4

import pytest
from jose import jwt

from dependencies import get_current_user_id

# Імітація лише зовнішньої перевірки через Auth Service
pytestmark = pytest.mark.usefixtures("mock_auth_service")

# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ JWT
# ==========================================================

@pytest.fixture
def jwt_headers_factory(test_settings):
    """Формування заголовків із підписаними тестовими JWT."""

    # Інтеграційне тестування потребує окремого тестового ключа
    assert test_settings.jwt_secret_key is not None

    def create_headers(user_id):

        issued_at = int(time())

        claims = {
            "sub": str(user_id),
            "iss": test_settings.jwt_issuer,
            "aud": test_settings.jwt_audience,
            "iat": issued_at,
            "exp": issued_at + 3600,
            "jti": str(uuid4()),
            "token_type": "access"
        }

        token = jwt.encode(
            claims,
            test_settings.jwt_secret_key.get_secret_value(),
            algorithm=test_settings.jwt_algorithm
        )

        return {
            "Authorization": f"Bearer {token}"
        }

    return create_headers


@pytest.fixture
def user_headers(jwt_headers_factory, test_user_id):
    """JWT першого тестового користувача."""

    return jwt_headers_factory(test_user_id)


@pytest.fixture
def other_headers(jwt_headers_factory, other_user_id):
    """JWT другого тестового користувача."""

    return jwt_headers_factory(other_user_id)


# ==========================================================
# 2. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_subject(client, headers, name="Тестова дисципліна"):
    """Створення дисципліни через захищений REST API."""

    response = client.post(
        "/subjects",
        headers=headers,
        json={"name": name}
    )

    assert response.status_code == 201, response.text

    return response.json()


def create_plan(client, headers, title="Тестовий план"):
    """Створення навчального плану через REST API."""

    response = client.post(
        "/plans",
        headers=headers,
        json={
            "title": title,
            "plan_type": "academic"
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


# ==========================================================
# 3. ПЕРЕВІРКА СПРАВЖНЬОЇ JWT-АВТЕНТИФІКАЦІЇ
# ==========================================================

def test_jwt_authentication_without_override(
    test_app,
    api_client,
    user_headers,
    test_user_id
):
    """Ідентифікатор власника отримується зі справжнього JWT."""

    # Підміна автентифікації не використовується
    assert get_current_user_id not in test_app.dependency_overrides

    subject = create_subject(api_client, user_headers)

    assert subject["user_id"] == str(test_user_id)


def test_jwt_subject_owner(
    api_client,
    user_headers,
    test_user_id
):
    """Власник дисципліни визначається з поля sub."""

    subject = create_subject(api_client, user_headers)

    assert subject["user_id"] == str(test_user_id)

    response = api_client.get(
        f"/subjects/{subject['id']}",
        headers=user_headers
    )

    assert response.status_code == 200
    assert response.json()["user_id"] == str(test_user_id)


def test_jwt_plan_owner(
    api_client,
    user_headers,
    test_user_id
):
    """Власник навчального плану визначається з JWT."""

    plan = create_plan(api_client, user_headers)

    assert plan["user_id"] == str(test_user_id)


# ==========================================================
# 4. ПЕРЕВІРКА ІЗОЛЯЦІЇ РЕСУРСІВ
# ==========================================================

@pytest.mark.parametrize(
    "resource",
    ["subjects", "plans"]
)
def test_jwt_list_isolation(
    api_client,
    user_headers,
    other_headers,
    resource
):
    """Кожен користувач отримує лише власні ресурси."""

    create_resource = (
        create_subject
        if resource == "subjects"
        else create_plan
    )

    first = create_resource(
        api_client,
        user_headers,
        "Ресурс першого користувача"
    )

    second = create_resource(
        api_client,
        other_headers,
        "Ресурс другого користувача"
    )

    first_response = api_client.get(
        f"/{resource}",
        headers=user_headers
    )

    second_response = api_client.get(
        f"/{resource}",
        headers=other_headers
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["total"] == 1
    assert second_data["total"] == 1

    assert {
        item["id"] for item in first_data["items"]
    } == {first["id"]}

    assert {
        item["id"] for item in second_data["items"]
    } == {second["id"]}


@pytest.mark.parametrize(
    "method",
    ["GET", "PATCH", "DELETE"]
)
@pytest.mark.parametrize(
    "resource",
    ["subjects", "plans"]
)
def test_jwt_foreign_resource_rejected(
    api_client,
    user_headers,
    other_headers,
    method,
    resource
):
    """Чужі ресурси не можна отримувати, змінювати або видаляти."""

    create_resource = (
        create_subject
        if resource == "subjects"
        else create_plan
    )

    original = create_resource(api_client, user_headers)

    path = f"/{resource}/{original['id']}"

    parameters = {}

    if method == "PATCH":

        field = "name" if resource == "subjects" else "title"

        parameters["json"] = {
            field: "Несанкціонована зміна"
        }

    # Спроба доступу від іншого тестового користувача
    response = api_client.request(
        method,
        path,
        headers=other_headers,
        **parameters
    )

    assert response.status_code == 404, response.text

    # Власник продовжує мати доступ до незміненого ресурсу
    owner_response = api_client.get(
        path,
        headers=user_headers
    )

    assert owner_response.status_code == 200
    assert owner_response.json() == original


# ==========================================================
# 5. ПЕРЕВІРКА ПОВ'ЯЗАНИХ РЕСУРСІВ
# ==========================================================

def test_jwt_foreign_subject_link_rejected(
    api_client,
    user_headers,
    other_headers
):
    """Чужу дисципліну не можна додати до власного плану."""

    plan = create_plan(api_client, user_headers)

    subject = create_subject(api_client, other_headers)

    path = f"/plans/{plan['id']}/subjects"

    response = api_client.post(
        path,
        headers=user_headers,
        json={
            "subject_id": subject["id"]
        }
    )

    assert response.status_code == 404, response.text

    # Перевірка відсутності несанкціонованого зв'язку
    response = api_client.get(
        path,
        headers=user_headers
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_jwt_foreign_plan_structure_rejected(
    api_client,
    user_headers,
    other_headers
):
    """Комплексна структура чужого плану недоступна."""

    plan = create_plan(api_client, user_headers)

    response = api_client.get(
        f"/plans/{plan['id']}/structure",
        headers=other_headers
    )

    assert response.status_code == 404


def test_jwt_user_id_injection_rejected(
    api_client,
    user_headers,
    other_user_id
):
    """Клієнт не може самостійно визначати власника ресурсу."""

    response = api_client.post(
        "/subjects",
        headers=user_headers,
        json={
            "name": "Тестова дисципліна",
            "user_id": str(other_user_id)
        }
    )

    assert response.status_code == 422

    # Некоректний запит не повинен створювати ресурс
    response = api_client.get(
        "/subjects",
        headers=user_headers
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 6. ПЕРЕВІРКА ДОЗВОЛЕНИХ ОПЕРАЦІЙ
# ==========================================================

def test_jwt_owner_can_update_and_delete(
    api_client,
    user_headers
):
    """Власник може оновити та видалити власний ресурс."""

    subject = create_subject(api_client, user_headers)

    path = f"/subjects/{subject['id']}"

    response = api_client.patch(
        path,
        headers=user_headers,
        json={
            "name": "Оновлена дисципліна"
        }
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Оновлена дисципліна"

    response = api_client.delete(
        path,
        headers=user_headers
    )

    assert response.status_code == 204

    response = api_client.get(
        path,
        headers=user_headers
    )

    assert response.status_code == 404


# ==========================================================
# 7. ПЕРЕВІРКА ОБОВ'ЯЗКОВОЇ ПРЕДМЕТНОЇ ФУНКЦІОНАЛЬНОСТІ
# ==========================================================

def test_jwt_learning_workflow(
    api_client,
    user_headers,
    other_headers,
    test_user_id
):
    """Створення плану, сесії та події зі справжнім JWT."""

    # Створення навчального плану
    plan = create_plan(api_client, user_headers)

    # Створення навчальної сесії
    response = api_client.post(
        "/sessions",
        headers=user_headers,
        json={
            "plan_id": plan["id"],
            "title": "Підготовка до захисту",
            "session_type": "defense_preparation",
            "start_at": "2026-12-10T10:00:00+02:00",
            "end_at": "2026-12-10T11:30:00+02:00"
        }
    )

    assert response.status_code == 201, response.text

    session = response.json()

    assert session["user_id"] == str(test_user_id)

    # Створення важливої події
    response = api_client.post(
        "/events",
        headers=user_headers,
        json={
            "plan_id": plan["id"],
            "title": "Захист практичної роботи",
            "event_type": "defense",
            "event_date": "2026-12-11"
        }
    )

    assert response.status_code == 201, response.text

    event = response.json()

    assert event["user_id"] == str(test_user_id)

    # Отримання комплексної структури навчального плану
    response = api_client.get(
        f"/plans/{plan['id']}/structure",
        headers=user_headers
    )

    assert response.status_code == 200

    structure = response.json()

    assert session["id"] in {
        item["id"] for item in structure["sessions"]
    }

    assert event["id"] in {
        item["id"] for item in structure["events"]
    }

    # Перевірка календаря двох користувачів
    calendar_params = {
        "date_from": "2026-12-01T00:00:00+02:00",
        "date_to": "2026-12-31T00:00:00+02:00"
    }

    owner_calendar = api_client.get(
        "/calendar",
        headers=user_headers,
        params=calendar_params
    )

    other_calendar = api_client.get(
        "/calendar",
        headers=other_headers,
        params=calendar_params
    )

    assert owner_calendar.status_code == 200
    assert other_calendar.status_code == 200

    owner_data = owner_calendar.json()
    other_data = other_calendar.json()

    assert owner_data["total"] == 2
    assert owner_data["session_count"] == 1
    assert owner_data["event_count"] == 1

    assert other_data["total"] == 0


# ==========================================================
# 8. ПЕРЕВІРКА ВІДСУТНОСТІ НЕСАНКЦІОНОВАНИХ ЗМІН
# ==========================================================

@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-test-token"}
    ]
)
def test_invalid_authentication_does_not_create_resource(
    api_client,
    user_headers,
    headers
):
    """Некоректна автентифікація не створює записів у БД."""

    response = api_client.post(
        "/subjects",
        headers=headers,
        json={
            "name": "Несанкціонований ресурс"
        }
    )

    assert response.status_code == 401

    response = api_client.get(
        "/subjects",
        headers=user_headers
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0

# ==========================================================
# 9. ПЕРЕВІРКА МІЖСЕРВІСНОЇ АВТЕНТИФІКАЦІЇ
# ==========================================================

@pytest.mark.parametrize("expected_status", [401, 503])
def test_auth_service_rejection_does_not_create_resource(
    api_client,
    user_headers,
    mock_auth_service,
    expected_status
):
    """Негативна перевірка Auth Service не створює записів у БД."""

    from exceptions import (
        UnauthorizedError,
        ServiceUnavailableError
    )

    # Імітація відхилення токена або недоступності Auth Service
    if expected_status == 401:
        mock_auth_service.side_effect = UnauthorizedError()
    else:
        mock_auth_service.side_effect = ServiceUnavailableError(
            "Authentication service unavailable"
        )

    # Спроба створення ресурсу з локально коректним JWT
    response = api_client.post(
        "/subjects",
        headers=user_headers,
        json={
            "name": "Несанкціонований ресурс"
        }
    )

    assert response.status_code == expected_status

    mock_auth_service.assert_called_once()

    # Відновлення успішної відповіді Auth Service
    mock_auth_service.side_effect = None

    # Перевірка відсутності створених записів у PostgreSQL
    response = api_client.get(
        "/subjects",
        headers=user_headers
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
