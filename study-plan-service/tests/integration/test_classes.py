
"""
Інтеграційні тести навчальних занять Study Plan Service.

Перевірка PostgreSQL, часових інтервалів,
предметних налаштувань та збереження важливих подій.
"""

from datetime import datetime
from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection
from services import classes as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def post_resource(client, path, data):

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def create_subject(client, name="Програмування"):

    return post_resource(
        client,
        "/subjects",
        {"name": name}
    )["id"]


def create_class(client, subject_id, **fields):

    return post_resource(
        client,
        "/classes",
        {
            "subject_id": subject_id,
            "class_type": "practical",
            "education_format": "online",
            "start_at": "2026-12-16T10:00:00+02:00",
            "end_at": "2026-12-16T11:30:00+02:00",
            **fields
        }
    )


def fetch_one(query, parameters=()):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(query, parameters)

            return cursor.fetchone()


def fetch_class(class_id):

    return fetch_one("""
        SELECT *
        FROM study_plan.scheduled_classes
        WHERE id = %s
    """, (UUID(class_id),))


def fetch_configuration(subject_id, class_type):

    return fetch_one("""
        SELECT *
        FROM study_plan.subject_class_types
        WHERE subject_id = %s
          AND class_type = %s
    """, (UUID(subject_id), class_type))


def fetch_event(event_id):

    return fetch_one("""
        SELECT *
        FROM study_plan.important_events
        WHERE id = %s
    """, (event_id,))


def parse_datetime(value):

    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


@pytest.fixture
def subject_id(authenticated_client):

    return create_subject(authenticated_client)


# ==========================================================
# 2. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_class_crud(authenticated_client, subject_id):

    lesson = create_class(
        authenticated_client,
        subject_id,
        class_number=3,
        teacher="Викладач",
        classroom="305",
        meeting_url="https://example.com/lesson",
        description="Початковий опис"
    )

    class_id = lesson["id"]
    path = f"/classes/{class_id}"

    record = fetch_class(class_id)

    assert record["subject_id"] == UUID(subject_id)
    assert record["class_number"] == 3
    assert record["teacher"] == "Викладач"

    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == lesson

    response = authenticated_client.patch(
        path,
        json={
            "class_number": 4,
            "education_format": "hybrid",
            "teacher": None,
            "classroom": "401",
            "meeting_url": None,
            "description": None
        }
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["class_number"] == 4
    assert result["education_format"] == "hybrid"
    assert result["teacher"] is None
    assert result["classroom"] == "401"
    assert result["meeting_url"] is None
    assert result["description"] is None
    assert result["created_at"] == lesson["created_at"]

    record = fetch_class(class_id)

    assert record["class_number"] == 4
    assert record["teacher"] is None

    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    assert fetch_class(class_id) is None

    assert authenticated_client.get(path).status_code == 404

    assert authenticated_client.delete(path).status_code == 404

    # Налаштування типу та дисципліна зберігаються
    assert fetch_configuration(
        subject_id, "practical"
    ) is not None

    assert authenticated_client.get(
        f"/subjects/{subject_id}"
    ).status_code == 200


# ==========================================================
# 3. АВТОМАТИЧНІ НАЛАШТУВАННЯ ТИПІВ
# ==========================================================

def test_automatic_class_type_configuration(
    authenticated_client,
    subject_id
):

    assert fetch_configuration(
        subject_id, "practical"
    ) is None

    first = create_class(
        authenticated_client,
        subject_id,
        class_number=3
    )

    configuration = fetch_configuration(
        subject_id, "practical"
    )

    assert configuration is not None
    assert configuration["total_classes"] is None

    second = create_class(
        authenticated_client,
        subject_id,
        class_number=4
    )

    assert first["id"] != second["id"]

    response = authenticated_client.get(
        f"/subjects/{subject_id}/class-types"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_class_number_constraint(
    authenticated_client,
    subject_id
):

    config_path = (
        f"/subjects/{subject_id}/class-types"
    )

    post_resource(
        authenticated_client,
        config_path,
        {
            "class_type": "practical",
            "total_classes": 7
        }
    )

    lesson = create_class(
        authenticated_client,
        subject_id,
        class_number=7
    )

    assert lesson["class_number"] == 7

    response = authenticated_client.post(
        "/classes",
        json={
            "subject_id": subject_id,
            "class_type": "practical",
            "class_number": 8,
            "education_format": "online",
            "start_at": "2026-12-16T08:00:00Z",
            "end_at": "2026-12-16T09:30:00Z"
        }
    )

    assert response.status_code == 409

    response = authenticated_client.patch(
        f"/classes/{lesson['id']}",
        json={"class_number": 8}
    )

    assert response.status_code == 409

    assert fetch_class(
        lesson["id"]
    )["class_number"] == 7

    # Зворотна перевірка компонента Subject Class Types
    response = authenticated_client.patch(
        f"{config_path}/practical",
        json={"total_classes": 6}
    )

    assert response.status_code == 409

    assert fetch_configuration(
        subject_id, "practical"
    )["total_classes"] == 7

    # Заняття без номера дозволено
    response = authenticated_client.patch(
        f"/classes/{lesson['id']}",
        json={"class_number": None}
    )

    assert response.status_code == 200

    response = authenticated_client.patch(
        f"{config_path}/practical",
        json={"total_classes": 1}
    )

    assert response.status_code == 200


# ==========================================================
# 4. ЧАСОВІ ПОЯСИ ТА ІНТЕРВАЛИ
# ==========================================================

def test_timezone_normalization(
    authenticated_client,
    subject_id
):

    lesson = create_class(
        authenticated_client,
        subject_id,
        start_at="2026-12-16T10:00:00+02:00",
        end_at="2026-12-16T11:30:00+02:00"
    )

    expected_start = parse_datetime(
        "2026-12-16T08:00:00Z"
    )

    expected_end = parse_datetime(
        "2026-12-16T09:30:00Z"
    )

    assert parse_datetime(
        lesson["start_at"]
    ) == expected_start

    assert parse_datetime(
        lesson["end_at"]
    ) == expected_end

    record = fetch_class(lesson["id"])

    assert record["start_at"] == expected_start
    assert record["end_at"] == expected_end

    assert (
        record["end_at"] - record["start_at"]
    ).total_seconds() == 5400


@pytest.mark.parametrize(
    "start_at,end_at,expected_status",
    [
        (
            "2026-12-16T10:00:00Z",
            "2026-12-16T09:00:00Z",
            400
        ),
        (
            "2026-12-16T10:00:00Z",
            "2026-12-16T10:00:00Z",
            400
        ),
        (
            "2026-12-16T10:00:00+02:00",
            "2026-12-16T08:00:00Z",
            400
        ),
        (
            "2026-12-16T10:00:00",
            "2026-12-16T11:30:00Z",
            422
        )
    ]
)
def test_invalid_time_interval(
    authenticated_client,
    subject_id,
    start_at,
    end_at,
    expected_status
):

    response = authenticated_client.post(
        "/classes",
        json={
            "subject_id": subject_id,
            "class_type": "lecture",
            "education_format": "online",
            "start_at": start_at,
            "end_at": end_at
        }
    )

    assert response.status_code == expected_status

    # Некоректний запит не створює налаштування типу
    assert fetch_configuration(
        subject_id, "lecture"
    ) is None


def test_partial_time_update(
    authenticated_client,
    subject_id
):

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    path = f"/classes/{lesson['id']}"

    response = authenticated_client.patch(
        path,
        json={"start_at": lesson["end_at"]}
    )

    assert response.status_code == 400

    assert authenticated_client.get(
        path
    ).json() == lesson

    response = authenticated_client.patch(
        path,
        json={
            "start_at": "2026-12-16T12:00:00+02:00",
            "end_at": "2026-12-16T13:30:00+02:00"
        }
    )

    assert response.status_code == 200

    assert parse_datetime(
        response.json()["start_at"]
    ) == parse_datetime(
        "2026-12-16T10:00:00Z"
    )


# ==========================================================
# 5. ФІЛЬТРАЦІЯ ТА ЧАСОВІ МЕЖІ
# ==========================================================

def test_class_time_overlap_filters(
    authenticated_client,
    subject_id
):

    intervals = [
        ("09:00", "10:00"),
        ("09:30", "10:30"),
        ("10:30", "11:30"),
        ("11:30", "12:30"),
        ("12:00", "13:00")
    ]

    lessons = []

    for start, end in intervals:

        lesson = create_class(
            authenticated_client,
            subject_id,
            start_at=f"2026-12-16T{start}:00Z",
            end_at=f"2026-12-16T{end}:00Z"
        )

        lessons.append(lesson)

    params = {
        "date_from": "2026-12-16T10:00:00Z",
        "date_to": "2026-12-16T12:00:00Z"
    }

    response = authenticated_client.get(
        "/classes",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3

    assert [
        item["id"]
        for item in result["items"]
    ] == [
        lessons[1]["id"],
        lessons[2]["id"],
        lessons[3]["id"]
    ]

    # Пагінація в межах відфільтрованого списку
    response = authenticated_client.get(
        "/classes",
        params={
            **params,
            "limit": 1,
            "offset": 1
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3

    assert response.json()["items"][0]["id"] == (
        lessons[2]["id"]
    )


def test_class_search_and_filters(
    authenticated_client,
    subject_id
):

    first = create_class(
        authenticated_client,
        subject_id,
        class_type="practical",
        education_format="online",
        teacher="Python Teacher"
    )

    create_class(
        authenticated_client,
        subject_id,
        class_type="lecture",
        education_format="online",
        teacher="Python Teacher"
    )

    create_class(
        authenticated_client,
        subject_id,
        class_type="practical",
        education_format="offline",
        teacher="Python Teacher"
    )

    create_class(
        authenticated_client,
        subject_id,
        class_type="practical",
        education_format="online",
        teacher="Another Teacher"
    )

    response = authenticated_client.get(
        "/classes",
        params={
            "subject_id": subject_id,
            "class_type": "practical",
            "education_format": "online",
            "search": "pYtHoN"
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1

    assert response.json()["items"][0]["id"] == first["id"]


def test_overlapping_classes_allowed(
    authenticated_client,
    subject_id
):

    first = create_class(
        authenticated_client,
        subject_id
    )

    second = create_class(
        authenticated_client,
        subject_id
    )

    assert first["id"] != second["id"]

    assert first["start_at"] == second["start_at"]
    assert first["end_at"] == second["end_at"]


# ==========================================================
# 6. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_class_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    first_subject = create_subject(
        first, "Дисципліна A"
    )

    second_subject = create_subject(
        second, "Дисципліна B"
    )

    lesson = create_class(
        first, first_subject
    )

    path = f"/classes/{lesson['id']}"

    assert second.get(path).status_code == 404

    assert second.patch(
        path,
        json={"description": "Стороння зміна"}
    ).status_code == 404

    assert second.delete(path).status_code == 404

    assert second.get(
        "/classes"
    ).json()["total"] == 0

    assert second.get(
        "/classes",
        params={"subject_id": first_subject}
    ).status_code == 404

    response = second.post(
        "/classes",
        json={
            "subject_id": first_subject,
            "class_type": "lecture",
            "education_format": "online",
            "start_at": "2026-12-16T08:00:00Z",
            "end_at": "2026-12-16T09:30:00Z"
        }
    )

    assert response.status_code == 404

    # Перенесення заняття до чужої дисципліни заборонено
    response = first.patch(
        path,
        json={"subject_id": second_subject}
    )

    assert response.status_code == 404

    assert first.get(path).json() == lesson


# ==========================================================
# 7. ЗМІНА ДИСЦИПЛІНИ ТА ТИПУ ЗАНЯТТЯ
# ==========================================================

def test_change_class_context(
    authenticated_client,
    subject_id
):

    other_subject = create_subject(
        authenticated_client,
        "Бази даних"
    )

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    response = authenticated_client.patch(
        f"/classes/{lesson['id']}",
        json={
            "subject_id": other_subject,
            "class_type": "lecture"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["subject_id"] == other_subject
    assert result["class_type"] == "lecture"

    assert fetch_configuration(
        other_subject, "lecture"
    ) is not None

    # Старе налаштування також зберігається
    assert fetch_configuration(
        subject_id, "practical"
    ) is not None


# ==========================================================
# 8. ПІДГОТОВКА ЗАЛЕЖНИХ ПОДІЙ
# ==========================================================

def insert_class_event(
    user_id,
    class_id,
    plan_id=None,
    task_id=None
):

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO study_plan.important_events (
                    user_id,
                    class_id,
                    plan_id,
                    task_id,
                    event_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                user_id,
                UUID(class_id),
                UUID(plan_id) if plan_id else None,
                UUID(task_id) if task_id else None,
                "defense",
                "Захист практичної роботи"
            ))

            return cursor.fetchone()[0]


def create_plan_context(client, subject_id):

    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план"
        }
    )

    post_resource(
        client,
        f"/plans/{plan['id']}/subjects",
        {"subject_id": subject_id}
    )

    return plan["id"]


# ==========================================================
# 9. УСПАДКУВАННЯ ЧАСУ ПОДІЇ
# ==========================================================

def test_class_event_inherits_updated_time(
    authenticated_client,
    subject_id,
    test_user_id
):

    plan_id = create_plan_context(
        authenticated_client,
        subject_id
    )

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    event_id = insert_class_event(
        test_user_id,
        lesson["id"],
        plan_id=plan_id
    )

    response = authenticated_client.patch(
        f"/classes/{lesson['id']}",
        json={
            "start_at": "2026-12-17T10:00:00Z",
            "end_at": "2026-12-17T11:30:00Z"
        }
    )

    assert response.status_code == 200

    updated = response.json()

    response = authenticated_client.get(
        f"/plans/{plan_id}/structure"
    )

    assert response.status_code == 200

    event = next(
        item
        for item in response.json()["events"]
        if item["id"] == str(event_id)
    )

    assert parse_datetime(
        event["start_at"]
    ) == parse_datetime(
        updated["start_at"]
    )

    assert parse_datetime(
        event["end_at"]
    ) == parse_datetime(
        updated["end_at"]
    )

    # Власний час події не дублюється
    record = fetch_event(event_id)

    assert record["start_at"] is None
    assert record["end_at"] is None
    assert record["class_id"] == UUID(lesson["id"])


# ==========================================================
# 10. ЗАХИСТ ДИСЦИПЛІНИ ПОВ'ЯЗАНИХ ПОДІЙ
# ==========================================================

def test_subject_change_with_events(
    authenticated_client,
    subject_id,
    test_user_id
):

    other_subject = create_subject(
        authenticated_client,
        "Інша дисципліна"
    )

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    event_id = insert_class_event(
        test_user_id,
        lesson["id"]
    )

    response = authenticated_client.patch(
        f"/classes/{lesson['id']}",
        json={"subject_id": other_subject}
    )

    assert response.status_code == 409

    assert fetch_class(
        lesson["id"]
    )["subject_id"] == UUID(subject_id)

    assert fetch_event(
        event_id
    )["class_id"] == UUID(lesson["id"])

    # Автоматичне налаштування нового типу
    # повинно бути відкочене разом із транзакцією
    assert fetch_configuration(
        other_subject, "practical"
    ) is None


# ==========================================================
# 11. БЕЗПЕЧНЕ ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    [
        "standalone_event",
        "plan_event",
        "task_with_subject",
        "task_without_subject",
        "module_task"
    ]
)
def test_safe_class_delete(
    authenticated_client,
    subject_id,
    test_user_id,
    mode
):

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    plan_id = None
    task_id = None

    if mode != "standalone_event":

        plan_id = create_plan_context(
            authenticated_client,
            subject_id
        )

    if mode in [
        "task_with_subject",
        "task_without_subject",
        "module_task"
    ]:

        task_data = {
            "task_type": "practical_work",
            "title": "Практична робота"
        }

        if mode == "module_task":

            module = post_resource(
                authenticated_client,
                "/modules",
                {
                    "plan_id": plan_id,
                    "subject_id": subject_id,
                    "title": "Предметний модуль"
                }
            )

            task_data["module_id"] = module["id"]

        else:

            task_data["plan_id"] = plan_id

            if mode == "task_with_subject":

                task_data["subject_id"] = subject_id

        task = post_resource(
            authenticated_client,
            "/tasks",
            task_data
        )

        task_id = task["id"]

    event_id = insert_class_event(
        test_user_id,
        lesson["id"],
        plan_id=plan_id if task_id is None else None,
        task_id=task_id
    )

    # Фактичний час до видалення заняття
    before = fetch_class(lesson["id"])

    response = authenticated_client.delete(
        f"/classes/{lesson['id']}"
    )

    assert response.status_code == 204, response.text

    assert fetch_class(lesson["id"]) is None

    # Важлива подія повинна залишитися
    event = fetch_event(event_id)

    assert event is not None

    assert event["class_id"] is None

    assert event["event_date"] is None

    assert event["start_at"] == before["start_at"]

    assert event["end_at"] == before["end_at"]

    assert event["title"] == "Захист практичної роботи"

    # Перевірка навчального контексту
    if mode in [
        "task_with_subject",
        "module_task"
    ]:

        # Дисципліна успадковується від завдання
        assert event["subject_id"] is None

    else:

        # Дисципліна заняття збережена безпосередньо
        assert event["subject_id"] == UUID(subject_id)

    if task_id is not None:

        assert event["task_id"] == UUID(task_id)

        assert event["plan_id"] is None

        assert authenticated_client.get(
            f"/tasks/{task_id}"
        ).status_code == 200

    elif plan_id is not None:

        assert event["plan_id"] == UUID(plan_id)

    # Перевірка фактичного контексту у структурі плану
    if plan_id is not None:

        response = authenticated_client.get(
            f"/plans/{plan_id}/structure"
        )

        assert response.status_code == 200

        item = next(
            value
            for value in response.json()["events"]
            if value["id"] == str(event_id)
        )

        assert item["plan_id"] == plan_id

        assert item["subject_id"] == subject_id

        assert item["class_id"] is None

        assert parse_datetime(
            item["start_at"]
        ) == before["start_at"]

    # Налаштування типу заняття не видаляється
    assert fetch_configuration(
        subject_id, "practical"
    ) is not None


# ==========================================================
# 12. АТОМАРНІСТЬ СТВОРЕННЯ
# ==========================================================

def test_class_create_rollback(
    authenticated_client,
    subject_id,
    monkeypatch
):

    def fail_create(*args, **kwargs):

        raise ForeignKeyViolation("Test creation conflict")

    monkeypatch.setattr(
        service.repository,
        "create_class",
        fail_create
    )

    response = authenticated_client.post(
        "/classes",
        json={
            "subject_id": subject_id,
            "class_type": "lecture",
            "education_format": "online",
            "start_at": "2026-12-16T08:00:00Z",
            "end_at": "2026-12-16T09:30:00Z"
        }
    )

    assert response.status_code == 409

    # Автоматично створене налаштування відкочено
    assert fetch_configuration(
        subject_id, "lecture"
    ) is None

    response = authenticated_client.get("/classes")

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 13. АТОМАРНІСТЬ ВИДАЛЕННЯ
# ==========================================================

def test_class_delete_rollback(
    authenticated_client,
    subject_id,
    test_user_id,
    monkeypatch
):

    lesson = create_class(
        authenticated_client,
        subject_id
    )

    event_id = insert_class_event(
        test_user_id,
        lesson["id"]
    )

    before = fetch_event(event_id)

    def fail_delete(*args, **kwargs):

        raise ForeignKeyViolation("Test deletion conflict")

    monkeypatch.setattr(
        service.repository,
        "delete_class",
        fail_delete
    )

    response = authenticated_client.delete(
        f"/classes/{lesson['id']}"
    )

    assert response.status_code == 409

    # Заняття залишилося
    assert fetch_class(lesson["id"]) is not None

    # Відокремлення події повністю відкочене
    after = fetch_event(event_id)

    assert after == before

    assert after["class_id"] == UUID(lesson["id"])

    assert after["start_at"] is None
    assert after["end_at"] is None



# ==========================================================
# 14. ПЕРЕВІРКА НЕОБОВ'ЯЗКОВОГО ФОРМАТУ НАВЧАННЯ
# ==========================================================

@pytest.mark.parametrize("explicit_null", [False, True])
def test_optional_education_format(
    authenticated_client,
    subject_id,
    explicit_null
):
    """Створення заняття без визначеного формату."""

    data = {
        "subject_id": subject_id,
        "class_type": "practical",
        "start_at": "2026-12-16T08:00:00Z",
        "end_at": "2026-12-16T09:30:00Z"
    }

    if explicit_null:
        data["education_format"] = None

    response = authenticated_client.post(
        "/classes",
        json=data
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["education_format"] is None
    assert fetch_class(result["id"])["education_format"] is None


def test_clear_education_format(
    authenticated_client,
    subject_id
):
    """Зміна та очищення формату навчання."""

    lesson = create_class(
        authenticated_client,
        subject_id,
        education_format="online"
    )

    path = f"/classes/{lesson['id']}"

    response = authenticated_client.patch(
        path,
        json={"education_format": None}
    )

    assert response.status_code == 200
    assert response.json()["education_format"] is None
    assert fetch_class(lesson["id"])["education_format"] is None

    # Повторне встановлення формату навчання
    response = authenticated_client.patch(
        path,
        json={"education_format": "hybrid"}
    )

    assert response.status_code == 200
    assert response.json()["education_format"] == "hybrid"
    assert fetch_class(lesson["id"])["education_format"] == "hybrid"
