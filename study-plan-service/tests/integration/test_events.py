
"""
Інтеграційні тести важливих подій Study Plan Service.

Перевірка реальних REST API та PostgreSQL,
часових режимів, навчального контексту,
цілісності даних і відкату транзакцій.
"""

from datetime import datetime, date
from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection
from services import events as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def post_resource(client, path, data):

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def event_data(**fields):

    return {
        "event_type": "defense",
        "title": "Захист практичної роботи",
        "event_date": "2026-12-16",
        **fields
    }


def create_event(client, **fields):

    return post_resource(
        client,
        "/events",
        event_data(**fields)
    )


def fetch_event(event_id):

    with get_connection() as connection:

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT *
                FROM study_plan.important_events
                WHERE id = %s
            """, (UUID(event_id),))

            return cursor.fetchone()


def parse_datetime(value):

    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


# ==========================================================
# 2. ПІДГОТОВКА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def create_context(client):

    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план"
        }
    )

    subject = post_resource(
        client,
        "/subjects",
        {"name": "Програмування"}
    )

    other_subject = post_resource(
        client,
        "/subjects",
        {"name": "Бази даних"}
    )

    for item in [subject, other_subject]:

        post_resource(
            client,
            f"/plans/{plan['id']}/subjects",
            {"subject_id": item["id"]}
        )

    module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan["id"],
            "subject_id": subject["id"],
            "title": "Предметний модуль"
        }
    )

    task = post_resource(
        client,
        "/tasks",
        {
            "module_id": module["id"],
            "task_type": "practical_work",
            "title": "Практична робота"
        }
    )

    general_task = post_resource(
        client,
        "/tasks",
        {
            "plan_id": plan["id"],
            "task_type": "homework",
            "title": "Загальне завдання"
        }
    )

    lesson = post_resource(
        client,
        "/classes",
        {
            "subject_id": subject["id"],
            "class_type": "practical",
            "education_format": "online",
            "start_at": "2026-12-16T10:00:00+02:00",
            "end_at": "2026-12-16T11:30:00+02:00"
        }
    )

    other_lesson = post_resource(
        client,
        "/classes",
        {
            "subject_id": other_subject["id"],
            "class_type": "lecture",
            "education_format": "online",
            "start_at": "2026-12-17T10:00:00+02:00",
            "end_at": "2026-12-17T11:30:00+02:00"
        }
    )

    return {
        "plan_id": plan["id"],
        "subject_id": subject["id"],
        "other_subject_id": other_subject["id"],
        "module_id": module["id"],
        "task_id": task["id"],
        "general_task_id": general_task["id"],
        "class_id": lesson["id"],
        "other_class_id": other_lesson["id"],
        "class_start": lesson["start_at"],
        "class_end": lesson["end_at"]
    }


@pytest.fixture
def event_context(authenticated_client):

    return create_context(authenticated_client)


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_event_crud(
    authenticated_client,
    test_user_id
):

    event = create_event(
        authenticated_client,
        event_type="deadline",
        title="Здати практичну роботу",
        description="Початковий опис",
        event_url="https://example.com/submission"
    )

    event_id = event["id"]
    path = f"/events/{event_id}"

    assert event["user_id"] == str(test_user_id)

    assert event["event_date"] == "2026-12-16"
    assert event["start_at"] is None
    assert event["end_at"] is None

    record = fetch_event(event_id)

    assert record["event_date"] == date(2026, 12, 16)

    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == event

    response = authenticated_client.patch(
        path,
        json={
            "title": "Оновлений дедлайн",
            "event_date": "2026-12-20",
            "description": None,
            "event_url": None
        }
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["title"] == "Оновлений дедлайн"
    assert result["event_date"] == "2026-12-20"
    assert result["description"] is None
    assert result["event_url"] is None
    assert result["created_at"] == event["created_at"]

    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    assert fetch_event(event_id) is None

    assert authenticated_client.get(path).status_code == 404

    assert authenticated_client.delete(path).status_code == 404


# ==========================================================
# 4. ЧАСОВІ РЕЖИМИ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    ["date", "point", "interval", "class"]
)
def test_event_time_modes(
    authenticated_client,
    event_context,
    mode
):

    ctx = event_context

    fields = {
        "event_date": None
    }

    if mode == "date":

        fields["event_date"] = "2026-12-16"

    elif mode == "point":

        fields["start_at"] = "2026-12-16T10:00:00+02:00"

    elif mode == "interval":

        fields["start_at"] = "2026-12-16T10:00:00+02:00"
        fields["end_at"] = "2026-12-16T11:30:00+02:00"

    elif mode == "class":

        fields["class_id"] = ctx["class_id"]

    event = create_event(
        authenticated_client,
        **fields
    )

    record = fetch_event(event["id"])

    if mode == "date":

        assert event["event_date"] == "2026-12-16"
        assert event["start_at"] is None
        assert event["end_at"] is None

    else:

        assert event["event_date"] is None

        assert parse_datetime(
            event["start_at"]
        ) == parse_datetime(
            "2026-12-16T08:00:00Z"
        )

        if mode == "point":

            assert event["end_at"] is None

        else:

            assert parse_datetime(
                event["end_at"]
            ) == parse_datetime(
                "2026-12-16T09:30:00Z"
            )

    if mode == "class":

        assert record["start_at"] is None
        assert record["end_at"] is None

        assert record["class_id"] == UUID(ctx["class_id"])

    elif mode in ["point", "interval"]:

        assert record["start_at"] == parse_datetime(
            "2026-12-16T08:00:00Z"
        )


@pytest.mark.parametrize(
    "fields,expected_status",
    [
        (
            {"event_date": None},
            400
        ),
        (
            {
                "event_date": None,
                "end_at": "2026-12-16T10:00:00Z"
            },
            400
        ),
        (
            {
                "event_date": "2026-12-16",
                "start_at": "2026-12-16T10:00:00Z"
            },
            400
        ),
        (
            {
                "event_date": None,
                "start_at": "2026-12-16T10:00:00Z",
                "end_at": "2026-12-16T09:00:00Z"
            },
            400
        ),
        (
            {
                "event_date": None,
                "start_at": "2026-12-16T10:00:00+02:00",
                "end_at": "2026-12-16T08:00:00Z"
            },
            400
        ),
        (
            {
                "event_date": None,
                "start_at": "2026-12-16T10:00:00"
            },
            422
        )
    ]
)
def test_invalid_time_modes(
    authenticated_client,
    fields,
    expected_status
):

    response = authenticated_client.post(
        "/events",
        json=event_data(**fields)
    )

    assert response.status_code == expected_status

    response = authenticated_client.get("/events")

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 5. ОБМЕЖЕННЯ ДЕДЛАЙНІВ
# ==========================================================

def test_deadline_restrictions(
    authenticated_client,
    event_context
):

    ctx = event_context

    date_deadline = create_event(
        authenticated_client,
        event_type="deadline"
    )

    timed_deadline = create_event(
        authenticated_client,
        event_type="deadline",
        event_date=None,
        start_at="2026-12-16T12:00:00Z"
    )

    assert date_deadline["event_date"] is not None
    assert timed_deadline["start_at"] is not None
    assert timed_deadline["end_at"] is None

    cases = [
        {
            "event_date": None,
            "class_id": ctx["class_id"]
        },
        {
            "event_date": None,
            "start_at": "2026-12-16T12:00:00Z",
            "end_at": "2026-12-16T13:00:00Z"
        }
    ]

    for fields in cases:

        response = authenticated_client.post(
            "/events",
            json=event_data(
                event_type="deadline",
                **fields
            )
        )

        assert response.status_code == 400

    response = authenticated_client.patch(
        f"/events/{timed_deadline['id']}",
        json={
            "end_at": "2026-12-16T13:00:00Z"
        }
    )

    assert response.status_code == 400


# ==========================================================
# 6. ПРЯМІ ТА УСПАДКОВАНІ ЗВ'ЯЗКИ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    [
        "standalone",
        "subject",
        "plan",
        "plan_subject",
        "task",
        "task_matching_subject",
        "class",
        "plan_class",
        "task_class",
        "general_task_subject",
        "general_task_class"
    ]
)
def test_event_context_variants(
    authenticated_client,
    event_context,
    mode
):

    ctx = event_context

    direct = {
        "subject_id": None,
        "plan_id": None,
        "task_id": None,
        "class_id": None
    }

    expected_plan = None
    expected_subject = None

    if mode in ["subject", "plan_subject"]:

        direct["subject_id"] = ctx["subject_id"]
        expected_subject = ctx["subject_id"]

    if mode in ["plan", "plan_subject", "plan_class"]:

        direct["plan_id"] = ctx["plan_id"]
        expected_plan = ctx["plan_id"]

    if mode in [
        "task",
        "task_matching_subject",
        "task_class"
    ]:

        direct["task_id"] = ctx["task_id"]
        expected_plan = ctx["plan_id"]
        expected_subject = ctx["subject_id"]

    if mode == "task_matching_subject":

        direct["subject_id"] = ctx["subject_id"]

    if mode in [
        "general_task_subject",
        "general_task_class"
    ]:

        direct["task_id"] = ctx["general_task_id"]
        expected_plan = ctx["plan_id"]
        expected_subject = ctx["subject_id"]

    if mode == "general_task_subject":

        direct["subject_id"] = ctx["subject_id"]

    if mode in [
        "class",
        "plan_class",
        "task_class",
        "general_task_class"
    ]:

        direct["class_id"] = ctx["class_id"]
        expected_subject = ctx["subject_id"]

    event = create_event(
        authenticated_client,
        event_date=(
            None
            if direct["class_id"] is not None
            else "2026-12-16"
        ),
        **direct
    )

    expected_direct = dict(direct)

    if mode == "task_matching_subject":

        expected_direct["subject_id"] = None

    assert event["plan_id"] == expected_plan
    assert event["subject_id"] == expected_subject

    assert event["direct_links"] == expected_direct

    record = fetch_event(event["id"])

    for field, value in expected_direct.items():

        assert record[field] == (
            UUID(value) if value else None
        )

    # Узгодженість зі структурою навчального плану
    if expected_plan is not None:

        response = authenticated_client.get(
            f"/plans/{expected_plan}/structure"
        )

        assert response.status_code == 200

        item = next(
            value
            for value in response.json()["events"]
            if value["id"] == event["id"]
        )

        assert item["plan_id"] == expected_plan
        assert item["subject_id"] == expected_subject


# ==========================================================
# 7. СУПЕРЕЧЛИВИЙ НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

def test_invalid_event_context(
    authenticated_client,
    event_context
):

    ctx = event_context

    unassigned = post_resource(
        authenticated_client,
        "/subjects",
        {"name": "Незалежна дисципліна"}
    )

    cases = [
        (
            {
                "task_id": ctx["task_id"],
                "plan_id": ctx["plan_id"]
            },
            400
        ),
        (
            {
                "event_date": None,
                "class_id": ctx["class_id"],
                "subject_id": ctx["subject_id"]
            },
            400
        ),
        (
            {
                "task_id": ctx["task_id"],
                "subject_id": ctx["other_subject_id"]
            },
            409
        ),
        (
            {
                "event_date": None,
                "task_id": ctx["task_id"],
                "class_id": ctx["other_class_id"]
            },
            409
        ),
        (
            {
                "plan_id": ctx["plan_id"],
                "subject_id": unassigned["id"]
            },
            409
        ),
        (
            {
                "task_id": ctx["general_task_id"],
                "subject_id": unassigned["id"]
            },
            409
        )
    ]

    for fields, expected_status in cases:

        response = authenticated_client.post(
            "/events",
            json=event_data(**fields)
        )

        assert response.status_code == expected_status

    response = authenticated_client.get("/events")

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 8. ПЕРЕХОДИ МІЖ ЧАСОВИМИ РЕЖИМАМИ
# ==========================================================

def test_event_time_mode_transitions(
    authenticated_client,
    event_context
):

    ctx = event_context

    event = create_event(
        authenticated_client,
        task_id=ctx["task_id"]
    )

    path = f"/events/{event['id']}"

    # Перехід від дати до точного часу
    response = authenticated_client.patch(
        path,
        json={
            "event_date": None,
            "start_at": "2026-12-16T08:00:00Z"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["event_date"] is None
    assert result["start_at"] is not None
    assert result["end_at"] is None

    # Перехід до часового інтервалу
    response = authenticated_client.patch(
        path,
        json={
            "end_at": "2026-12-16T09:30:00Z"
        }
    )

    assert response.status_code == 200
    assert response.json()["end_at"] is not None

    # Перехід до успадкованого часу заняття
    response = authenticated_client.patch(
        path,
        json={
            "start_at": None,
            "end_at": None,
            "class_id": ctx["class_id"]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["class_id"] == ctx["class_id"]

    assert parse_datetime(
        result["start_at"]
    ) == parse_datetime(ctx["class_start"])

    record = fetch_event(event["id"])

    assert record["start_at"] is None
    assert record["end_at"] is None

    # Повернення до події з конкретною датою
    response = authenticated_client.patch(
        path,
        json={
            "class_id": None,
            "event_date": "2026-12-18"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["class_id"] is None
    assert result["event_date"] == "2026-12-18"
    assert result["start_at"] is None
    assert result["end_at"] is None

    assert result["plan_id"] == ctx["plan_id"]
    assert result["subject_id"] == ctx["subject_id"]


def test_invalid_partial_update_preserves_event(
    authenticated_client,
    event_context
):

    ctx = event_context

    event = create_event(
        authenticated_client,
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    path = f"/events/{event['id']}"

    cases = [
        {"event_date": "2026-12-18"},
        {"start_at": "2026-12-16T12:00:00Z"},
        {"class_id": None},
        {"event_type": "deadline"},
        {"plan_id": ctx["plan_id"]}
    ]

    for fields in cases:

        response = authenticated_client.patch(
            path,
            json=fields
        )

        assert response.status_code == 400

        assert authenticated_client.get(
            path
        ).json() == event


# ==========================================================
# 9. ЧАСОВІ МЕЖІ: ТОЧКИ ТА ІНТЕРВАЛИ
# ==========================================================

def test_event_time_boundary_filters(
    authenticated_client
):

    events = {}

    # Точкові події
    for name, time in [
        ("before", "09:59"),
        ("start", "10:00"),
        ("inside", "11:00"),
        ("end", "12:00")
    ]:

        events[name] = create_event(
            authenticated_client,
            title=name,
            event_date=None,
            start_at=f"2026-12-16T{time}:00Z"
        )

    # Подія завершується на нижній межі
    events["touch_start"] = create_event(
        authenticated_client,
        title="touch_start",
        event_date=None,
        start_at="2026-12-16T09:00:00Z",
        end_at="2026-12-16T10:00:00Z"
    )

    # Подія перетинає нижню межу
    events["overlap"] = create_event(
        authenticated_client,
        title="overlap",
        event_date=None,
        start_at="2026-12-16T09:30:00Z",
        end_at="2026-12-16T10:30:00Z"
    )

    params = {
        "date_from": "2026-12-16T10:00:00Z",
        "date_to": "2026-12-16T12:00:00Z"
    }

    response = authenticated_client.get(
        "/events",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3

    assert [
        item["id"]
        for item in result["items"]
    ] == [
        events["overlap"]["id"],
        events["start"]["id"],
        events["inside"]["id"]
    ]

    # Перевірка пагінації
    response = authenticated_client.get(
        "/events",
        params={
            **params,
            "limit": 1,
            "offset": 1
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 3

    assert response.json()["items"][0]["id"] == (
        events["start"]["id"]
    )


# ==========================================================
# 10. ЛОКАЛЬНІ КАЛЕНДАРНІ ДНІ
# ==========================================================

@pytest.mark.parametrize(
    "day,start,end",
    [
        (
            "2026-12-16",
            "2026-12-15T22:00:00Z",
            "2026-12-16T22:00:00Z"
        ),
        (
            "2026-07-16",
            "2026-07-15T21:00:00Z",
            "2026-07-16T21:00:00Z"
        ),
        (
            "2026-03-29",
            "2026-03-28T22:00:00Z",
            "2026-03-29T21:00:00Z"
        ),
        (
            "2026-10-25",
            "2026-10-24T21:00:00Z",
            "2026-10-25T22:00:00Z"
        )
    ]
)
def test_local_date_boundaries(
    authenticated_client,
    day,
    start,
    end
):

    event = create_event(
        authenticated_client,
        event_type="deadline",
        event_date=day
    )

    # Подія належить локальному календарному дню
    response = authenticated_client.get(
        "/events",
        params={
            "date_from": start,
            "date_to": end
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 1

    assert response.json()["items"][0]["id"] == event["id"]

    # На початку наступного дня подія не включається
    response = authenticated_client.get(
        "/events",
        params={"date_from": end}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0

    # Подія не включається до попереднього дня
    response = authenticated_client.get(
        "/events",
        params={"date_to": start}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 11. ПОШУК І ФІЛЬТРАЦІЯ ЗА КОНТЕКСТОМ
# ==========================================================

def test_event_context_filters(
    authenticated_client,
    event_context
):

    ctx = event_context

    first = create_event(
        authenticated_client,
        title="Python Defense",
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    second = create_event(
        authenticated_client,
        title="Підготовка",
        description="Python Practice",
        event_date="2026-12-18",
        task_id=ctx["task_id"]
    )

    create_event(
        authenticated_client,
        title="Python Deadline",
        event_type="deadline",
        task_id=ctx["task_id"]
    )

    create_event(
        authenticated_client,
        title="Python Standalone"
    )

    response = authenticated_client.get(
        "/events",
        params={
            "plan_id": ctx["plan_id"],
            "subject_id": ctx["subject_id"],
            "task_id": ctx["task_id"],
            "module_id": ctx["module_id"],
            "event_type": "defense",
            "search": "pYtHoN"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2

    assert [
        item["id"]
        for item in result["items"]
    ] == [
        first["id"],
        second["id"]
    ]

    response = authenticated_client.get(
        "/events",
        params={
            "class_id": ctx["class_id"]
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 1

    assert response.json()["items"][0]["id"] == first["id"]


# ==========================================================
# 12. УСПАДКУВАННЯ ОНОВЛЕНОГО ЧАСУ ЗАНЯТТЯ
# ==========================================================

def test_class_time_update_is_inherited(
    authenticated_client,
    event_context
):

    ctx = event_context

    event = create_event(
        authenticated_client,
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    response = authenticated_client.patch(
        f"/classes/{ctx['class_id']}",
        json={
            "start_at": "2026-12-20T10:00:00Z",
            "end_at": "2026-12-20T11:30:00Z"
        }
    )

    assert response.status_code == 200

    lesson = response.json()

    response = authenticated_client.get(
        f"/events/{event['id']}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["start_at"] == lesson["start_at"]
    assert result["end_at"] == lesson["end_at"]

    record = fetch_event(event["id"])

    assert record["start_at"] is None
    assert record["end_at"] is None

    # Подія також повинна потрапляти
    # у новий часовий інтервал
    response = authenticated_client.get(
        "/events",
        params={
            "date_from": "2026-12-20T10:30:00Z",
            "date_to": "2026-12-20T11:00:00Z"
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 1

    assert response.json()["items"][0]["id"] == event["id"]


# ==========================================================
# 13. ЗБЕРЕЖЕННЯ ПОДІЙ ПРИ ВИДАЛЕННІ РЕСУРСІВ
# ==========================================================

@pytest.mark.parametrize(
    "order",
    ["task_first", "class_first"]
)
def test_event_survives_task_and_class_delete(
    authenticated_client,
    event_context,
    order
):

    ctx = event_context

    event = create_event(
        authenticated_client,
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    task_path = f"/tasks/{ctx['task_id']}"
    class_path = f"/classes/{ctx['class_id']}"

    paths = (
        [task_path, class_path]
        if order == "task_first"
        else [class_path, task_path]
    )

    for path in paths:

        response = authenticated_client.delete(path)

        assert response.status_code == 204, response.text

        response = authenticated_client.get(
            f"/events/{event['id']}"
        )

        assert response.status_code == 200

        result = response.json()

        assert result["plan_id"] == ctx["plan_id"]
        assert result["subject_id"] == ctx["subject_id"]
        assert result["start_at"] == event["start_at"]
        assert result["end_at"] == event["end_at"]

    result = authenticated_client.get(
        f"/events/{event['id']}"
    ).json()

    assert result["task_id"] is None
    assert result["class_id"] is None

    assert result["direct_links"] == {
        "subject_id": ctx["subject_id"],
        "plan_id": ctx["plan_id"],
        "task_id": None,
        "class_id": None
    }

    record = fetch_event(event["id"])

    assert record["plan_id"] == UUID(ctx["plan_id"])
    assert record["subject_id"] == UUID(ctx["subject_id"])
    assert record["start_at"] is not None
    assert record["end_at"] is not None


def test_delete_event_preserves_related_resources(
    authenticated_client,
    event_context
):

    ctx = event_context

    event = create_event(
        authenticated_client,
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    task_before = authenticated_client.get(
        f"/tasks/{ctx['task_id']}"
    ).json()

    class_before = authenticated_client.get(
        f"/classes/{ctx['class_id']}"
    ).json()

    response = authenticated_client.delete(
        f"/events/{event['id']}"
    )

    assert response.status_code == 204

    assert fetch_event(event["id"]) is None

    assert authenticated_client.get(
        f"/tasks/{ctx['task_id']}"
    ).json() == task_before

    assert authenticated_client.get(
        f"/classes/{ctx['class_id']}"
    ).json() == class_before


# ==========================================================
# 14. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_event_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    ctx = create_context(first)

    event = create_event(
        first,
        event_date=None,
        task_id=ctx["task_id"],
        class_id=ctx["class_id"]
    )

    path = f"/events/{event['id']}"

    assert second.get(path).status_code == 404

    assert second.patch(
        path,
        json={"title": "Стороння зміна"}
    ).status_code == 404

    assert second.delete(path).status_code == 404

    assert second.get("/events").json()["total"] == 0

    for field in [
        "plan_id",
        "subject_id",
        "task_id",
        "class_id"
    ]:

        fields = {field: ctx[field]}

        if field == "class_id":
            fields["event_date"] = None

        response = second.post(
            "/events",
            json=event_data(**fields)
        )

        assert response.status_code == 404

    for field in [
        "plan_id",
        "subject_id",
        "task_id",
        "class_id",
        "module_id"
    ]:

        response = second.get(
            "/events",
            params={field: ctx[field]}
        )

        assert response.status_code == 404

    own_event = create_event(second)

    response = second.patch(
        f"/events/{own_event['id']}",
        json={
            "event_date": None,
            "class_id": ctx["class_id"]
        }
    )

    assert response.status_code == 404

    assert first.get(path).json() == event


# ==========================================================
# 15. АТОМАРНІСТЬ ОПЕРАЦІЙ
# ==========================================================

def test_event_create_rollback(
    authenticated_client,
    monkeypatch
):

    original_create = service.repository.create_event

    def fail_after_create(*args, **kwargs):

        original_create(*args, **kwargs)

        raise ForeignKeyViolation(
            "Test creation conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "create_event",
        fail_after_create
    )

    response = authenticated_client.post(
        "/events",
        json=event_data()
    )

    assert response.status_code == 409

    response = authenticated_client.get("/events")

    assert response.status_code == 200
    assert response.json()["total"] == 0


@pytest.mark.parametrize(
    "operation",
    ["update_event", "delete_event"]
)
def test_event_write_rollback(
    authenticated_client,
    monkeypatch,
    operation
):

    event = create_event(authenticated_client)

    before = fetch_event(event["id"])

    original_operation = getattr(
        service.repository,
        operation
    )

    def fail_after_write(*args, **kwargs):

        original_operation(*args, **kwargs)

        raise ForeignKeyViolation(
            "Test write conflict"
        )

    monkeypatch.setattr(
        service.repository,
        operation,
        fail_after_write
    )

    path = f"/events/{event['id']}"

    if operation == "update_event":

        response = authenticated_client.patch(
            path,
            json={"title": "Зміна для відкату"}
        )

    else:

        response = authenticated_client.delete(path)

    assert response.status_code == 409

    assert fetch_event(event["id"]) == before

    assert authenticated_client.get(
        path
    ).json() == event


# ==========================================================
# 16. УЗГОДЖЕНІСТЬ EVENTS І CALENDAR
# ==========================================================

@pytest.mark.parametrize(
    "zone,start,end",
    [
        (
            "Europe/Kyiv",
            "2026-12-15T22:00:00Z",
            "2026-12-16T22:00:00Z"
        ),
        (
            "Europe/Warsaw",
            "2026-12-15T23:00:00Z",
            "2026-12-16T23:00:00Z"
        ),
        (
            "UTC",
            "2026-12-16T00:00:00Z",
            "2026-12-17T00:00:00Z"
        ),
        (
            "America/New_York",
            "2026-12-16T05:00:00Z",
            "2026-12-17T05:00:00Z"
        )
    ]
)
def test_events_calendar_timezone_consistency(
    authenticated_client,
    zone,
    start,
    end
):
    """Перевірка однакової фільтрації локальних дат."""

    event = create_event(
        authenticated_client,
        event_type="deadline",
        event_date="2026-12-16"
    )

    params = {
        "date_from": start,
        "date_to": end,
        "timezone": zone
    }

    events_response = authenticated_client.get(
        "/events",
        params=params
    )

    calendar_response = authenticated_client.get(
        "/calendar",
        params={
            **params,
            "item_type": "event"
        }
    )

    assert events_response.status_code == 200
    assert calendar_response.status_code == 200

    events = events_response.json()
    calendar = calendar_response.json()

    assert events["total"] == 1
    assert calendar["total"] == 1

    assert events["items"][0]["id"] == event["id"]
    assert calendar["items"][0]["id"] == event["id"]

    assert events["items"][0]["event_date"] == "2026-12-16"
    assert calendar["items"][0]["date"] == "2026-12-16"

    # Перевірка виключної верхньої межі локального дня
    response = authenticated_client.get(
        "/events",
        params={
            "date_from": end,
            "timezone": zone
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0

    # Перевірка нижньої межі локального дня
    response = authenticated_client.get(
        "/events",
        params={
            "date_to": start,
            "timezone": zone
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_events_invalid_timezone(authenticated_client):
    """Некоректний часовий пояс повинен відхилятися."""

    response = authenticated_client.get(
        "/events",
        params={"timezone": "Invalid/Timezone"}
    )

    assert response.status_code == 422
