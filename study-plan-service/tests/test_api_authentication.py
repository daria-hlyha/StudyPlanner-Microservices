
"""
Автоматизовані тести захисту предметних REST API
Study Plan Service.

Перевіряється обов'язковість JWT-автентифікації
для всіх захищених предметних операцій.
"""

import re

import pytest


# ==========================================================
# 1. ПЕРЕЛІК ПРЕДМЕТНИХ REST API
# ==========================================================

TEST_RESOURCE_ID = "33333333-3333-4333-8333-333333333333"

PUBLIC_OPERATIONS = [
    ("GET", "/dictionaries"),
    ("GET", "/dictionaries/plan_type")
]

PROTECTED_OPERATIONS = [
    # Навчальні дисципліни
    ("GET", "/subjects"),
    ("POST", "/subjects"),
    ("GET", "/subjects/{subject_id}"),
    ("PATCH", "/subjects/{subject_id}"),
    ("DELETE", "/subjects/{subject_id}"),

    # Навчальні плани
    ("GET", "/plans"),
    ("GET", "/plans/shared"),
    ("POST", "/plans"),
    ("GET", "/plans/{plan_id}"),
    ("PATCH", "/plans/{plan_id}"),
    ("DELETE", "/plans/{plan_id}"),
    ("GET", "/plans/{plan_id}/structure"),

    # Зв'язки планів і дисциплін
    ("GET", "/plans/{plan_id}/subjects"),
    ("POST", "/plans/{plan_id}/subjects"),
    ("DELETE", "/plans/{plan_id}/subjects/{subject_id}"),

    # Типи навчальних занять
    ("GET", "/subjects/{subject_id}/class-types"),
    ("POST", "/subjects/{subject_id}/class-types"),
    ("GET", "/subjects/{subject_id}/class-types/{class_type}"),
    ("PATCH", "/subjects/{subject_id}/class-types/{class_type}"),
    ("DELETE", "/subjects/{subject_id}/class-types/{class_type}"),

    # Навчальні модулі
    ("GET", "/modules"),
    ("POST", "/modules"),
    ("PATCH", "/modules/reorder"),
    ("GET", "/modules/{module_id}"),
    ("PATCH", "/modules/{module_id}"),
    ("DELETE", "/modules/{module_id}"),

    # Навчальні завдання
    ("GET", "/tasks"),
    ("POST", "/tasks"),
    ("GET", "/tasks/{task_id}"),
    ("PATCH", "/tasks/{task_id}"),
    ("DELETE", "/tasks/{task_id}"),

    # Навчальні заняття
    ("GET", "/classes"),
    ("POST", "/classes"),
    ("GET", "/classes/{class_id}"),
    ("PATCH", "/classes/{class_id}"),
    ("DELETE", "/classes/{class_id}"),

    # Навчальні сесії
    ("GET", "/sessions"),
    ("POST", "/sessions"),
    ("GET", "/sessions/{session_id}"),
    ("PATCH", "/sessions/{session_id}"),
    ("DELETE", "/sessions/{session_id}"),

    # Важливі події
    ("GET", "/events"),
    ("POST", "/events"),
    ("GET", "/events/{event_id}"),
    ("PATCH", "/events/{event_id}"),
    ("DELETE", "/events/{event_id}"),

    # Навчальний календар
    ("GET", "/calendar")
]

DOMAIN_PREFIXES = {
    "/dictionaries",
    "/subjects",
    "/plans",
    "/modules",
    "/tasks",
    "/classes",
    "/sessions",
    "/events",
    "/calendar"
}

HTTP_METHODS = {"get", "post", "patch", "delete"}


# ==========================================================
# 2. ПІДГОТОВКА ТЕСТОВИХ HTTP-ЗАПИТІВ
# ==========================================================

def prepare_path(path):
    """Заміна параметрів маршруту тестовими значеннями."""

    path = path.replace("{class_type}", "lecture")

    return re.sub(
        r"\{[^}]+\}",
        TEST_RESOURCE_ID,
        path
    )


def prepare_request(method, path):
    """Формування параметрів тестового запиту."""

    parameters = {}

    if method in {"POST", "PATCH"}:
        parameters["json"] = {}

    if path == "/calendar":
        parameters["params"] = {
            "date_from": "2026-12-01T00:00:00+02:00",
            "date_to": "2026-12-31T00:00:00+02:00"
        }

    return parameters


# ==========================================================
# 3. ПЕРЕВІРКА ПОВНОТИ ЗАХИСТУ REST API
# ==========================================================

def test_domain_operation_inventory(test_app):
    """Перевірка повного переліку предметних операцій."""

    paths = test_app.openapi()["paths"]

    actual_operations = set()

    for path, operations in paths.items():

        prefix = "/" + path.strip("/").split("/")[0]

        if prefix not in DOMAIN_PREFIXES:
            continue

        for method in operations:

            if method in HTTP_METHODS:
                actual_operations.add(
                    (method.upper(), path)
                )

    expected_operations = set(PROTECTED_OPERATIONS)

    expected_operations.update({
        ("GET", "/dictionaries"),
        ("GET", "/dictionaries/{category}")
    })

    assert len(PROTECTED_OPERATIONS) == 47
    assert len(expected_operations) == 49
    assert actual_operations == expected_operations


@pytest.mark.parametrize(
    "method,path",
    PROTECTED_OPERATIONS
)
def test_protected_operation_requires_bearer(
    api_client,
    method,
    path
):
    """Кожна захищена операція вимагає JWT."""

    response = api_client.request(
        method,
        prepare_path(path),
        **prepare_request(method, path)
    )

    assert response.status_code == 401, (
        f"{method} {path}: {response.text}"
    )

    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "method,path",
    PROTECTED_OPERATIONS
)
def test_protected_operation_rejects_invalid_token(
    api_client,
    method,
    path
):
    """Некоректний JWT не надає доступу до ресурсів."""

    response = api_client.request(
        method,
        prepare_path(path),
        headers={
            "Authorization": "Bearer invalid-test-token"
        },
        **prepare_request(method, path)
    )

    assert response.status_code == 401, (
        f"{method} {path}: {response.text}"
    )

    assert response.headers["WWW-Authenticate"] == "Bearer"


# ==========================================================
# 4. ПЕРЕВІРКА ПУБЛІЧНИХ МАРШРУТІВ
# ==========================================================

@pytest.mark.parametrize(
    "method,path",
    PUBLIC_OPERATIONS
)
def test_public_operation_without_token(
    api_client,
    method,
    path
):
    """Предметні довідники доступні без JWT."""

    response = api_client.request(method, path)

    assert response.status_code == 200


# ==========================================================
# 5. ПЕРЕВІРКА ДОКУМЕНТАЦІЇ OPENAPI
# ==========================================================

def test_openapi_bearer_security_scheme(test_app):
    """OpenAPI містить схему Bearer-автентифікації."""

    specification = test_app.openapi()

    security_schemes = specification[
        "components"
    ]["securitySchemes"]

    assert security_schemes["HTTPBearer"]["type"] == "http"
    assert security_schemes["HTTPBearer"]["scheme"] == "bearer"


def test_openapi_protected_operations(test_app):
    """Усі захищені операції документують Bearer-доступ."""

    paths = test_app.openapi()["paths"]

    for method, path in PROTECTED_OPERATIONS:

        operation = paths[path][method.lower()]

        assert {"HTTPBearer": []} in operation.get(
            "security",
            []
        ), f"Відсутня схема безпеки: {method} {path}"


def test_openapi_public_operations(test_app):
    """Публічні операції не вимагають JWT в OpenAPI."""

    paths = test_app.openapi()["paths"]

    public_paths = [
        "/dictionaries",
        "/dictionaries/{category}"
    ]

    for path in public_paths:

        assert not paths[path]["get"].get("security")
