
"""
Інтеграційні тести навчального календаря Study Plan Service.

Перевірка реальної взаємодії предметних компонентів,
PostgreSQL, часових поясів, фільтрації та групування.
"""

from datetime import datetime

import pytest

from services import calendar as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

DEFAULT_PARAMS = {
    "date_from": "2026-12-15T22:00:00Z",
    "date_to": "2026-12-16T22:00:00Z"
}


def post_resource(client, path, data):

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def get_calendar(client, **fields):

    response = client.get(
        "/calendar",
        params={**DEFAULT_PARAMS, **fields}
    )

    assert response.status_code == 200, response.text

    return response.json()


def create_subject(client, name="Програмування"):

    return post_resource(
        client,
        "/subjects",
        {"name": name}
    )


def create_class(client, subject_id, **fields):

    return post_resource(
        client,
        "/classes",
        {
            "subject_id": subject_id,
            "class_type": "practical",
            "class_number": 5,
            "education_format": "online",
            "start_at": "2026-12-16T10:00:00+02:00",
            "end_at": "2026-12-16T11:30:00+02:00",
            **fields
        }
    )


def create_session(client, **fields):

    return post_resource(
        client,
        "/sessions",
        {
            "session_type": "defense_preparation",
            "title": "Підготовка до захисту",
            "start_at": "2026-12-16T15:00:00+02:00",
            "end_at": "2026-12-16T16:30:00+02:00",
            **fields
        }
    )


def create_event(client, **fields):

    return post_resource(
        client,
        "/events",
        {
            "event_type": "deadline",
            "title": "Здати практичну роботу",
            "event_date": "2026-12-16",
            **fields
        }
    )


def parse_datetime(value):

    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


def flatten_items(result):
    """Отримання всіх елементів, включно зі згрупованими."""

    items = []

    for item in result["items"]:

        items.append(item)
        items.extend(item["related_events"])

    return items


# ==========================================================
# 2. ПІДГОТОВКА ПОВНОГО НАВЧАЛЬНОГО КОНТЕКСТУ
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

    subject = create_subject(client)

    post_resource(
        client,
        f"/plans/{plan['id']}/subjects",
        {"subject_id": subject["id"]}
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
            "title": "Практична робота №3"
        }
    )

    lesson = create_class(
        client,
        subject["id"],
        teacher="Викладач Python"
    )

    session = create_session(
        client,
        task_id=task["id"]
    )

    deadline = create_event(
        client,
        task_id=task["id"]
    )

    defense = create_event(
        client,
        task_id=task["id"],
        class_id=lesson["id"],
        event_type="defense",
        title="Захист практичної роботи",
        event_date=None
    )

    return {
        "plan_id": plan["id"],
        "subject_id": subject["id"],
        "module_id": module["id"],
        "task_id": task["id"],
        "class_id": lesson["id"],
        "session_id": session["id"],
        "deadline_id": deadline["id"],
        "defense_id": defense["id"]
    }


@pytest.fixture
def calendar_context(authenticated_client):

    return create_context(authenticated_client)


# ==========================================================
# 3. ПОВНИЙ ТА ПОРОЖНІЙ КАЛЕНДАР
# ==========================================================

def test_empty_calendar(authenticated_client):

    result = get_calendar(authenticated_client)

    assert result["total"] == 0
    assert result["items"] == []
    assert result["class_count"] == 0
    assert result["session_count"] == 0
    assert result["event_count"] == 0
    assert result["grouped_event_count"] == 0


def test_combined_calendar(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    result = get_calendar(authenticated_client)

    assert result["timezone"] == "Europe/Kyiv"

    assert result["total"] == 3
    assert result["class_count"] == 1
    assert result["session_count"] == 1
    assert result["event_count"] == 2
    assert result["grouped_event_count"] == 1

    # Дедлайн, заняття, навчальна сесія
    assert [
        item["id"] for item in result["items"]
    ] == [
        ctx["deadline_id"],
        ctx["class_id"],
        ctx["session_id"]
    ]

    deadline, lesson, session = result["items"]

    assert deadline["all_day"] is True
    assert deadline["start_at"] is None
    assert deadline["date"] == "2026-12-16"

    assert lesson["item_type"] == "class"
    assert lesson["duration_minutes"] == 90
    assert lesson["subject_name"] == "Програмування"
    assert lesson["weekday"] == "Середа"
    assert lesson["details"]["class_number"] == 5

    assert len(lesson["related_events"]) == 1

    defense = lesson["related_events"][0]

    assert defense["id"] == ctx["defense_id"]
    assert defense["class_id"] == ctx["class_id"]
    assert defense["task_id"] == ctx["task_id"]
    assert defense["start_at"] == lesson["start_at"]
    assert defense["end_at"] == lesson["end_at"]

    assert session["plan_id"] == ctx["plan_id"]
    assert session["subject_id"] == ctx["subject_id"]
    assert session["module_id"] == ctx["module_id"]
    assert session["task_id"] == ctx["task_id"]

    assert session["duration_minutes"] == 90


# ==========================================================
# 4. ФІЛЬТРАЦІЯ ЗА КАТЕГОРІЯМИ
# ==========================================================

@pytest.mark.parametrize(
    "types,counts,total,grouped",
    [
        (["class"], (1, 0, 0), 1, 0),
        (["session"], (0, 1, 0), 1, 0),
        (["event"], (0, 0, 2), 2, 0),
        (["class", "event"], (1, 0, 2), 2, 1),
        (["class", "session"], (1, 1, 0), 2, 0),
        (["session", "event"], (0, 1, 2), 3, 0)
    ]
)
def test_item_type_filters(
    authenticated_client,
    calendar_context,
    types,
    counts,
    total,
    grouped
):

    result = get_calendar(
        authenticated_client,
        item_type=types
    )

    assert (
        result["class_count"],
        result["session_count"],
        result["event_count"]
    ) == counts

    assert result["total"] == total
    assert result["grouped_event_count"] == grouped

    assert all(
        item["item_type"] in types
        for item in flatten_items(result)
    )


def test_event_without_class_in_selection(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    result = get_calendar(
        authenticated_client,
        item_type=["event"],
        event_type="defense"
    )

    assert result["total"] == 1
    assert result["grouped_event_count"] == 0

    event = result["items"][0]

    assert event["id"] == ctx["defense_id"]
    assert event["class_id"] == ctx["class_id"]
    assert event["related_events"] == []


def test_multiple_events_grouped(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    extra = create_event(
        authenticated_client,
        class_id=ctx["class_id"],
        task_id=ctx["task_id"],
        event_date=None,
        event_type="submission",
        title="Здача практичної роботи"
    )

    result = get_calendar(authenticated_client)

    lesson = next(
        item
        for item in result["items"]
        if item["id"] == ctx["class_id"]
    )

    assert result["event_count"] == 3
    assert result["grouped_event_count"] == 2
    assert result["total"] == 3

    assert {
        item["id"] for item in lesson["related_events"]
    } == {
        ctx["defense_id"],
        extra["id"]
    }


# ==========================================================
# 5. ФІЛЬТРАЦІЯ ЗА НАВЧАЛЬНИМ КОНТЕКСТОМ
# ==========================================================

def test_plan_filter(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    unrelated = create_subject(
        authenticated_client,
        "Інша дисципліна"
    )

    create_class(
        authenticated_client,
        unrelated["id"]
    )

    create_session(authenticated_client)
    create_event(authenticated_client)

    result = get_calendar(
        authenticated_client,
        plan_id=ctx["plan_id"]
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 1
    assert result["event_count"] == 2

    assert {
        item["id"] for item in flatten_items(result)
    } == {
        ctx["class_id"],
        ctx["session_id"],
        ctx["deadline_id"],
        ctx["defense_id"]
    }

    lesson = next(
        item for item in result["items"]
        if item["item_type"] == "class"
    )

    # Заняття належить дисципліні, а не безпосередньо плану
    assert lesson["plan_id"] is None


def test_subject_filter(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    create_session(authenticated_client)
    create_event(authenticated_client)

    result = get_calendar(
        authenticated_client,
        subject_id=ctx["subject_id"]
    )

    assert len(flatten_items(result)) == 4

    assert all(
        item["subject_id"] == ctx["subject_id"]
        for item in flatten_items(result)
    )


@pytest.mark.parametrize(
    "field",
    ["module_id", "task_id"]
)
def test_inherited_context_filters(
    authenticated_client,
    calendar_context,
    field
):

    ctx = calendar_context

    result = get_calendar(
        authenticated_client,
        **{field: ctx[field]}
    )

    assert result["class_count"] == 0
    assert result["session_count"] == 1
    assert result["event_count"] == 2
    assert result["grouped_event_count"] == 0

    assert {
        item["id"] for item in result["items"]
    } == {
        ctx["session_id"],
        ctx["deadline_id"],
        ctx["defense_id"]
    }


def test_class_filter(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    result = get_calendar(
        authenticated_client,
        class_id=ctx["class_id"]
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 0
    assert result["event_count"] == 1
    assert result["grouped_event_count"] == 1
    assert result["total"] == 1


# ==========================================================
# 6. ТИПОСПЕЦИФІЧНІ ФІЛЬТРИ
# ==========================================================

def test_class_type_filter(
    authenticated_client,
    calendar_context
):

    result = get_calendar(
        authenticated_client,
        class_type="lecture"
    )

    # Фільтр впливає лише на категорію class
    assert result["class_count"] == 0
    assert result["session_count"] == 1
    assert result["event_count"] == 2
    assert result["grouped_event_count"] == 0


def test_session_type_filter(
    authenticated_client,
    calendar_context
):

    result = get_calendar(
        authenticated_client,
        session_type="reading"
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 0
    assert result["event_count"] == 2
    assert result["grouped_event_count"] == 1


def test_event_type_filter(
    authenticated_client,
    calendar_context
):

    result = get_calendar(
        authenticated_client,
        event_type="deadline"
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 1
    assert result["event_count"] == 1
    assert result["grouped_event_count"] == 0


def test_education_format_filter(
    authenticated_client,
    calendar_context
):

    result = get_calendar(
        authenticated_client,
        education_format="offline"
    )

    assert result["class_count"] == 0
    assert result["session_count"] == 1
    assert result["event_count"] == 2
    assert result["grouped_event_count"] == 0


def test_calendar_search(
    authenticated_client,
    calendar_context
):

    result = get_calendar(
        authenticated_client,
        search="пРоГрАмУвАнНя"
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 1
    assert result["event_count"] == 2

    # Пошук за викладачем знаходить заняття
    result = get_calendar(
        authenticated_client,
        search="Python"
    )

    assert result["class_count"] == 1
    assert result["session_count"] == 0
    assert result["event_count"] == 0


# ==========================================================
# 7. ЧАСОВІ ПОЯСИ
# ==========================================================

@pytest.mark.parametrize(
    "zone,hour",
    [
        ("UTC", 8),
        ("Europe/Kyiv", 10),
        ("Europe/Warsaw", 9),
        ("America/New_York", 3),
        ("Asia/Tokyo", 17)
    ]
)
def test_calendar_timezone(
    authenticated_client,
    calendar_context,
    zone,
    hour
):

    result = get_calendar(
        authenticated_client,
        timezone=zone
    )

    lesson = next(
        item for item in result["items"]
        if item["item_type"] == "class"
    )

    assert result["timezone"] == zone

    assert parse_datetime(
        lesson["start_at"]
    ).hour == hour

    assert parse_datetime(
        lesson["start_at"]
    ) == parse_datetime(
        "2026-12-16T08:00:00Z"
    )

    assert lesson["duration_minutes"] == 90

    # Пов'язана подія має такий самий локальний час
    assert lesson["related_events"][0]["start_at"] == (
        lesson["start_at"]
    )


def test_local_date_and_weekday(authenticated_client):

    session = create_session(
        authenticated_client,
        start_at="2026-12-16T23:30:00Z",
        end_at="2026-12-17T00:30:00Z"
    )

    params = {
        "date_from": "2026-12-16T23:00:00Z",
        "date_to": "2026-12-17T01:00:00Z"
    }

    utc_result = get_calendar(
        authenticated_client,
        timezone="UTC",
        **params
    )

    kyiv_result = get_calendar(
        authenticated_client,
        timezone="Europe/Kyiv",
        **params
    )

    utc_item = utc_result["items"][0]
    kyiv_item = kyiv_result["items"][0]

    assert utc_item["id"] == session["id"]
    assert kyiv_item["id"] == session["id"]

    assert utc_item["date"] == "2026-12-16"
    assert utc_item["weekday"] == "Середа"

    assert kyiv_item["date"] == "2026-12-17"
    assert kyiv_item["weekday"] == "Четвер"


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
def test_local_calendar_day_boundaries(
    authenticated_client,
    day,
    start,
    end
):

    event = create_event(
        authenticated_client,
        event_date=day
    )

    result = get_calendar(
        authenticated_client,
        date_from=start,
        date_to=end,
        timezone="Europe/Kyiv"
    )

    assert result["total"] == 1
    assert result["items"][0]["id"] == event["id"]
    assert result["items"][0]["date"] == day

    # Наступна доба не повинна містити цю подію
    next_day = parse_datetime(end)

    from datetime import timedelta

    result = get_calendar(
        authenticated_client,
        date_from=end,
        date_to=(next_day + timedelta(days=1)).isoformat()
    )

    assert result["total"] == 0


# ==========================================================
# 8. ЧАСОВІ МЕЖІ РІЗНИХ КАТЕГОРІЙ
# ==========================================================

def test_calendar_time_boundaries(authenticated_client):

    subject = create_subject(authenticated_client)

    # Заняття закінчується на нижній межі — виключається
    create_class(
        authenticated_client,
        subject["id"],
        start_at="2026-12-16T09:00:00Z",
        end_at="2026-12-16T10:00:00Z"
    )

    lesson = create_class(
        authenticated_client,
        subject["id"],
        start_at="2026-12-16T09:30:00Z",
        end_at="2026-12-16T10:30:00Z"
    )

    session = create_session(
        authenticated_client,
        start_at="2026-12-16T11:30:00Z",
        end_at="2026-12-16T12:30:00Z"
    )

    # Сесія починається на верхній межі — виключається
    create_session(
        authenticated_client,
        start_at="2026-12-16T12:00:00Z",
        end_at="2026-12-16T13:00:00Z"
    )

    event = create_event(
        authenticated_client,
        event_date=None,
        start_at="2026-12-16T10:00:00Z"
    )

    create_event(
        authenticated_client,
        event_date=None,
        start_at="2026-12-16T12:00:00Z"
    )

    result = get_calendar(
        authenticated_client,
        date_from="2026-12-16T10:00:00Z",
        date_to="2026-12-16T12:00:00Z"
    )

    assert result["total"] == 3

    assert [
        item["id"] for item in result["items"]
    ] == [
        lesson["id"],
        event["id"],
        session["id"]
    ]


# ==========================================================
# 9. ДИНАМІЧНЕ ОНОВЛЕННЯ КАЛЕНДАРЯ
# ==========================================================

def test_class_time_update_in_calendar(
    authenticated_client,
    calendar_context
):

    ctx = calendar_context

    response = authenticated_client.patch(
        f"/classes/{ctx['class_id']}",
        json={
            "start_at": "2026-12-16T18:00:00Z",
            "end_at": "2026-12-16T19:30:00Z"
        }
    )

    assert response.status_code == 200

    result = get_calendar(authenticated_client)

    lesson = next(
        item for item in result["items"]
        if item["id"] == ctx["class_id"]
    )

    assert lesson["start_at"] == "2026-12-16T20:00:00+02:00"

    assert lesson["related_events"][0]["start_at"] == (
        lesson["start_at"]
    )

    assert lesson["related_events"][0]["end_at"] == (
        lesson["end_at"]
    )


def test_class_delete_removes_calendar_event(authenticated_client, calendar_context):
    ctx = calendar_context
    response = authenticated_client.delete(f"/classes/{ctx['class_id']}")
    assert response.status_code == 204
    result = get_calendar(authenticated_client)
    assert result["class_count"] == 0
    assert result["event_count"] == 1
    assert result["grouped_event_count"] == 0
    assert {item["id"] for item in flatten_items(result)} == {ctx["session_id"], ctx["deadline_id"]}


def test_task_delete_removes_calendar_dependencies(authenticated_client, calendar_context):
    ctx = calendar_context
    response = authenticated_client.delete(f"/tasks/{ctx['task_id']}")
    assert response.status_code == 204
    result = get_calendar(authenticated_client)
    assert result["class_count"] == 1
    assert result["session_count"] == 0
    assert result["event_count"] == 0
    assert {item["id"] for item in flatten_items(result)} == {ctx["class_id"]}


# ==========================================================
# 10. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_calendar_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    ctx = create_context(first)

    own_session = create_session(second)

    first_result = get_calendar(first)
    second_result = get_calendar(second)

    assert len(flatten_items(first_result)) == 4

    assert second_result["total"] == 1

    assert second_result["items"][0]["id"] == own_session["id"]

    for field in [
        "plan_id",
        "subject_id",
        "module_id",
        "task_id",
        "class_id"
    ]:

        response = second.get(
            "/calendar",
            params={
                **DEFAULT_PARAMS,
                field: ctx[field]
            }
        )

        assert response.status_code == 404


# ==========================================================
# 11. ОБМЕЖЕННЯ ЧАСОВОГО ІНТЕРВАЛУ
# ==========================================================

@pytest.mark.parametrize(
    "start,end",
    [
        (
            "2026-12-16T10:00:00Z",
            "2026-12-16T10:00:00Z"
        ),
        (
            "2026-12-16T11:00:00Z",
            "2026-12-16T10:00:00Z"
        ),
        (
            "2026-01-01T00:00:00Z",
            "2028-01-01T00:00:00Z"
        )
    ]
)
def test_invalid_calendar_intervals(
    authenticated_client,
    start,
    end
):

    response = authenticated_client.get(
        "/calendar",
        params={
            "date_from": start,
            "date_to": end
        }
    )

    assert response.status_code == 400


# ==========================================================
# 12. ОБМЕЖЕННЯ КІЛЬКОСТІ ЗАПИСІВ
# ==========================================================

def test_calendar_record_limit(
    authenticated_client,
    calendar_context,
    monkeypatch
):

    # Початковий календар містить чотири записи,
    # хоча після групування має три елементи.
    monkeypatch.setattr(service, "MAX_CALENDAR_ITEMS", 4)

    result = get_calendar(authenticated_client)

    assert result["total"] == 3

    # Ліміт застосовується до початкових записів,
    # а не до кількості елементів після групування.
    monkeypatch.setattr(service, "MAX_CALENDAR_ITEMS", 3)

    response = authenticated_client.get(
        "/calendar",
        params=DEFAULT_PARAMS
    )

    assert response.status_code == 400

    assert "too many items" in response.json()["detail"]

    # Звуження вибірки дозволяє отримати результат
    result = get_calendar(
        authenticated_client,
        item_type=["class", "session"]
    )

    assert result["total"] == 2



def test_subject_delete_removes_dependencies_preserves_independent_records(authenticated_client, calendar_context):
    ctx = calendar_context
    independent = create_session(authenticated_client)
    other_subject = create_subject(authenticated_client)
    other_lesson = create_class(authenticated_client, other_subject["id"])
    response = authenticated_client.delete(f"/subjects/{ctx['subject_id']}")
    assert response.status_code == 204, response.text
    for path, key in [("subjects", "subject_id"), ("modules", "module_id"), ("tasks", "task_id"),
                      ("classes", "class_id"), ("sessions", "session_id"), ("events", "deadline_id"), ("events", "defense_id")]:
        assert authenticated_client.get(f"/{path}/{ctx[key]}").status_code == 404
    plan = authenticated_client.get(f"/plans/{ctx['plan_id']}/structure")
    assert plan.status_code == 200
    for collection in ("subjects", "modules", "tasks", "sessions", "events"):
        assert plan.json()[collection] == []
    assert authenticated_client.get(f"/subjects/{other_subject['id']}").status_code == 200
    assert authenticated_client.get(f"/classes/{other_lesson['id']}").status_code == 200
    assert authenticated_client.get(f"/sessions/{independent['id']}").status_code == 200
    assert {item["id"] for item in flatten_items(get_calendar(authenticated_client))} == {independent["id"], other_lesson["id"]}


def test_subject_delete_rejects_other_owner_with_dependencies(client_factory, test_user_id, other_user_id):
    first = client_factory(test_user_id)
    second = client_factory(other_user_id)
    ctx = create_context(first)
    assert second.delete(f"/subjects/{ctx['subject_id']}").status_code == 404
    assert len(flatten_items(get_calendar(first))) == 4
