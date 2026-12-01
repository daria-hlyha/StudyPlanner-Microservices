
"""
Комплексні інтеграційні тести Study Plan Service.

Перевірка цілісності навчального контексту,
збереження залежних ресурсів, ізоляції користувачів
та атомарності видалення навчального плану.
"""

from psycopg.errors import ForeignKeyViolation

from services import plans as plans_service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def post_resource(client, path, data):
    """Створення ресурсу через REST API."""

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def get_resource(client, path):
    """Отримання ресурсу через REST API."""

    response = client.get(path)

    assert response.status_code == 200, response.text

    return response.json()


def delete_resource(client, path):
    """Видалення ресурсу через REST API."""

    response = client.delete(path)

    assert response.status_code == 204, response.text


def get_calendar(client):
    """Отримання календаря за тестовий день."""

    response = client.get(
        "/calendar",
        params={
            "date_from": "2026-12-15T22:00:00Z",
            "date_to": "2026-12-16T22:00:00Z",
            "timezone": "Europe/Kyiv"
        }
    )

    assert response.status_code == 200, response.text

    return response.json()


def flatten_calendar(calendar):
    """Об'єднання звичайних та згрупованих елементів."""

    result = {}

    for item in calendar["items"]:

        result[item["id"]] = item

        for event in item["related_events"]:
            result[event["id"]] = event

    return result


# ==========================================================
# 2. СТВОРЕННЯ КОМПЛЕКСНОГО НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def create_context(client):

    # Навчальний план
    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план"
        }
    )

    plan_id = plan["id"]

    # Навчальна дисципліна
    subject = post_resource(
        client,
        "/subjects",
        {"name": "Програмування"}
    )

    subject_id = subject["id"]

    post_resource(
        client,
        f"/plans/{plan_id}/subjects",
        {"subject_id": subject_id}
    )

    # Предметний модуль
    module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan_id,
            "subject_id": subject_id,
            "title": "Предметний модуль"
        }
    )

    # Загальний модуль без дисципліни
    general_module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan_id,
            "title": "Загальний модуль"
        }
    )

    # Завдання предметного модуля
    module_task = post_resource(
        client,
        "/tasks",
        {
            "module_id": module["id"],
            "task_type": "practical_work",
            "title": "Завдання предметного модуля"
        }
    )

    # Завдання загального модуля з власною дисципліною
    general_task = post_resource(
        client,
        "/tasks",
        {
            "module_id": general_module["id"],
            "subject_id": subject_id,
            "task_type": "homework",
            "title": "Завдання загального модуля"
        }
    )

    # Завдання з прямим навчальним контекстом
    direct_task = post_resource(
        client,
        "/tasks",
        {
            "plan_id": plan_id,
            "subject_id": subject_id,
            "task_type": "laboratory_work",
            "title": "Безпосереднє завдання плану"
        }
    )

    # Навчальне заняття
    lesson = post_resource(
        client,
        "/classes",
        {
            "subject_id": subject_id,
            "class_type": "practical",
            "class_number": 5,
            "education_format": "online",
            "start_at": "2026-12-16T08:00:00Z",
            "end_at": "2026-12-16T09:30:00Z"
        }
    )

    # Сесія, пов'язана із завданням
    task_session = post_resource(
        client,
        "/sessions",
        {
            "task_id": module_task["id"],
            "session_type": "defense_preparation",
            "title": "Підготовка до захисту",
            "start_at": "2026-12-16T10:00:00Z",
            "end_at": "2026-12-16T11:30:00Z"
        }
    )

    # Сесія з прямим контекстом плану
    direct_session = post_resource(
        client,
        "/sessions",
        {
            "plan_id": plan_id,
            "subject_id": subject_id,
            "session_type": "self_study",
            "title": "Самостійне навчання",
            "start_at": "2026-12-16T12:00:00Z",
            "end_at": "2026-12-16T13:00:00Z"
        }
    )

    # Дедлайн завдання
    deadline = post_resource(
        client,
        "/events",
        {
            "task_id": module_task["id"],
            "event_type": "deadline",
            "title": "Здати практичну роботу",
            "event_date": "2026-12-16"
        }
    )

    # Захист під час заняття
    defense = post_resource(
        client,
        "/events",
        {
            "task_id": module_task["id"],
            "class_id": lesson["id"],
            "event_type": "defense",
            "title": "Захист практичної роботи"
        }
    )

    # Подія, безпосередньо пов'язана з планом
    direct_event = post_resource(
        client,
        "/events",
        {
            "plan_id": plan_id,
            "subject_id": subject_id,
            "event_type": "exam",
            "title": "Іспит",
            "start_at": "2026-12-16T14:00:00Z",
            "end_at": "2026-12-16T15:00:00Z"
        }
    )

    # Подія плану, яка успадковує час заняття
    class_event = post_resource(
        client,
        "/events",
        {
            "plan_id": plan_id,
            "class_id": lesson["id"],
            "event_type": "submission",
            "title": "Здача роботи під час заняття"
        }
    )

    return {
        "plan_id": plan_id,
        "subject_id": subject_id,
        "module_id": module["id"],
        "general_module_id": general_module["id"],
        "module_task_id": module_task["id"],
        "general_task_id": general_task["id"],
        "direct_task_id": direct_task["id"],
        "class_id": lesson["id"],
        "task_session_id": task_session["id"],
        "direct_session_id": direct_session["id"],
        "deadline_id": deadline["id"],
        "defense_id": defense["id"],
        "direct_event_id": direct_event["id"],
        "class_event_id": class_event["id"]
    }


# ==========================================================
# 3. ПОВНЕ ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_plan_delete_removes_owned_resources(
    authenticated_client
):
    client = authenticated_client
    ctx = create_context(client)

    plan_path = f"/plans/{ctx['plan_id']}"

    before = get_resource(
        client,
        f"{plan_path}/structure"
    )

    assert len(before["subjects"]) == 1
    assert len(before["modules"]) == 2
    assert len(before["tasks"]) == 3
    assert len(before["sessions"]) == 2
    assert len(before["events"]) == 4

    subject_before = get_resource(
        client,
        f"/subjects/{ctx['subject_id']}"
    )

    class_before = get_resource(
        client,
        f"/classes/{ctx['class_id']}"
    )

    config_before = get_resource(
        client,
        f"/subjects/{ctx['subject_id']}/class-types"
    )

    delete_resource(client, plan_path)

    # План і його модулі видалені
    assert client.get(plan_path).status_code == 404

    for key in ["module_id", "general_module_id"]:

        assert client.get(
            f"/modules/{ctx[key]}"
        ).status_code == 404

    # Дисципліна, заняття та налаштування незмінні
    assert get_resource(
        client,
        f"/subjects/{ctx['subject_id']}"
    ) == subject_before

    assert get_resource(
        client,
        f"/classes/{ctx['class_id']}"
    ) == class_before

    assert get_resource(
        client,
        f"/subjects/{ctx['subject_id']}/class-types"
    ) == config_before

    # Усі залежні ресурси видалено.
    for endpoint, keys in (
        ("tasks", ["module_task_id", "general_task_id", "direct_task_id"]),
        ("sessions", ["task_session_id", "direct_session_id"]),
        ("events", ["deadline_id", "defense_id", "direct_event_id", "class_event_id"]),
    ):
        for key in keys:
            assert client.get(f"/{endpoint}/{ctx[key]}").status_code == 404


# ==========================================================
# 4. ОНОВЛЕННЯ КАЛЕНДАРЯ ПІСЛЯ ВИДАЛЕННЯ ПЛАНУ
# ==========================================================

def test_plan_delete_removes_owned_calendar_entries(
    authenticated_client
):
    client = authenticated_client
    ctx = create_context(client)

    before = get_calendar(client)

    assert before["class_count"] == 1
    assert before["session_count"] == 2
    assert before["event_count"] == 4
    assert before["grouped_event_count"] == 2
    assert before["total"] == 5

    before_items = flatten_calendar(before)

    delete_resource(
        client,
        f"/plans/{ctx['plan_id']}"
    )

    after = get_calendar(client)
    after_items = flatten_calendar(after)

    # Залишається лише незалежне заняття.
    assert set(after_items) == {ctx["class_id"]}
    assert after["class_count"] == 1
    assert after["session_count"] == 0
    assert after["event_count"] == 0
    assert after["grouped_event_count"] == 0
    assert after["total"] == 1
    assert not after_items[ctx["class_id"]]["related_events"]
    assert after_items[ctx["class_id"]]["title"] == before_items[ctx["class_id"]]["title"]


# ==========================================================
# 5. НЕЗАЛЕЖНІСТЬ ІНШИХ НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

def test_plan_delete_preserves_other_plan(
    authenticated_client
):
    client = authenticated_client
    ctx = create_context(client)

    # Інший план використовує ту саму дисципліну
    other_plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "exam_preparation",
            "title": "Підготовка до сесії"
        }
    )

    other_plan_id = other_plan["id"]

    post_resource(
        client,
        f"/plans/{other_plan_id}/subjects",
        {"subject_id": ctx["subject_id"]}
    )

    other_module = post_resource(
        client,
        "/modules",
        {
            "plan_id": other_plan_id,
            "subject_id": ctx["subject_id"],
            "title": "Підготовка до іспиту"
        }
    )

    other_task = post_resource(
        client,
        "/tasks",
        {
            "module_id": other_module["id"],
            "task_type": "homework",
            "title": "Повторення матеріалу"
        }
    )

    other_session = post_resource(
        client,
        "/sessions",
        {
            "task_id": other_task["id"],
            "session_type": "revision",
            "title": "Повторення лекцій",
            "start_at": "2026-12-16T16:00:00Z",
            "end_at": "2026-12-16T17:00:00Z"
        }
    )

    other_event = post_resource(
        client,
        "/events",
        {
            "task_id": other_task["id"],
            "event_type": "deadline",
            "title": "Завершити підготовку",
            "event_date": "2026-12-16"
        }
    )

    other_path = f"/plans/{other_plan_id}/structure"

    before = get_resource(client, other_path)

    delete_resource(
        client,
        f"/plans/{ctx['plan_id']}"
    )

    after = get_resource(client, other_path)

    assert after == before

    calendar = get_calendar(client)
    items = flatten_calendar(calendar)

    assert items[other_session["id"]]["plan_id"] == (
        other_plan_id
    )

    assert items[other_event["id"]]["plan_id"] == (
        other_plan_id
    )


# ==========================================================
# 6. ІЗОЛЯЦІЯ НАВЧАЛЬНОГО КОНТЕКСТУ КОРИСТУВАЧІВ
# ==========================================================

def test_plan_delete_preserves_other_user_resources(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    first_ctx = create_context(first)
    second_ctx = create_context(second)

    second_path = (
        f"/plans/{second_ctx['plan_id']}/structure"
    )

    structure_before = get_resource(
        second,
        second_path
    )

    calendar_before = get_calendar(second)

    # Сторонній користувач не може видалити чужий план
    response = second.delete(
        f"/plans/{first_ctx['plan_id']}"
    )

    assert response.status_code == 404

    # Власник видаляє свій план
    delete_resource(
        first,
        f"/plans/{first_ctx['plan_id']}"
    )

    # Дані іншого користувача залишаються незмінними
    assert get_resource(
        second,
        second_path
    ) == structure_before

    assert get_calendar(second) == calendar_before


# ==========================================================
# 7. АТОМАРНІСТЬ ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_plan_delete_context_rollback(
    authenticated_client,
    monkeypatch
):
    client = authenticated_client
    ctx = create_context(client)

    plan_path = f"/plans/{ctx['plan_id']}"

    structure_before = get_resource(
        client,
        f"{plan_path}/structure"
    )

    calendar_before = get_calendar(client)

    task_before = get_resource(
        client,
        f"/tasks/{ctx['module_task_id']}"
    )

    original_delete = plans_service.repository.delete_plan

    def fail_after_delete(*args, **kwargs):

        # Виконуємо справжнє видалення у транзакції
        deleted = original_delete(*args, **kwargs)

        assert deleted is True

        # Імітуємо конфлікт до фіксації транзакції
        raise ForeignKeyViolation(
            "Test plan deletion conflict"
        )

    monkeypatch.setattr(
        plans_service.repository,
        "delete_plan",
        fail_after_delete
    )

    response = client.delete(plan_path)

    assert response.status_code == 409, response.text

    # План, модулі та всі залежні ресурси відновлені
    assert get_resource(
        client,
        f"{plan_path}/structure"
    ) == structure_before

    assert get_resource(
        client,
        f"/tasks/{ctx['module_task_id']}"
    ) == task_before

    assert get_calendar(client) == calendar_before
