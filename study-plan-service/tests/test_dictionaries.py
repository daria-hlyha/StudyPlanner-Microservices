
"""
Автоматизовані тести предметних довідників
Study Plan Service.
"""

import pytest

from dictionaries import (
    DICTIONARIES,
    get_dictionary,
    get_all_dictionaries
)

from exceptions import NotFoundError


# ==========================================================
# 1. ОЧІКУВАНА СТРУКТУРА ДОВІДНИКІВ
# ==========================================================

EXPECTED_COUNTS = {
    "plan_type": 6,
    "assessment_type": 4,
    "class_type": 8,
    "education_format": 3,
    "task_type": 11,
    "session_type": 11,
    "event_type": 9
}


# ==========================================================
# 2. ПЕРЕВІРКА ПРЕДМЕТНИХ ДОВІДНИКІВ
# ==========================================================

def test_dictionary_categories():
    """Перевірка переліку категорій."""

    assert set(DICTIONARIES) == set(EXPECTED_COUNTS)


@pytest.mark.parametrize(
    "category,count",
    list(EXPECTED_COUNTS.items())
)
def test_dictionary_item_counts(category, count):
    """Перевірка кількості значень довідника."""

    items = get_dictionary(category)

    assert len(items) == count

    assert len({
        item["code"]
        for item in items
    }) == count

    for item in items:

        assert set(item) == {"code", "label"}

        assert item["code"]

        assert item["label"].strip()


def test_total_dictionary_items():
    """Перевірка загальної кількості значень."""

    result = get_all_dictionaries()

    assert len(result) == 7

    assert sum(
        len(items)
        for items in result.values()
    ) == 52


def test_unknown_dictionary():
    """Перевірка невідомої категорії."""

    with pytest.raises(NotFoundError):

        get_dictionary("unknown")


def test_dictionary_result_is_independent():
    """Зміна відповіді не змінює початковий довідник."""

    result = get_dictionary("plan_type")

    result[0]["label"] = "Modified"

    assert (
        get_dictionary("plan_type")[0]["label"]
        != "Modified"
    )


# ==========================================================
# 3. ПЕРЕВІРКА REST API
# ==========================================================

def test_get_all_dictionaries(api_client):
    """Отримання всіх довідників через REST API."""

    response = api_client.get("/dictionaries")

    assert response.status_code == 200

    assert response.json() == get_all_dictionaries()


@pytest.mark.parametrize(
    "category,count",
    list(EXPECTED_COUNTS.items())
)
def test_get_dictionary(api_client, category, count):
    """Отримання конкретного довідника через REST API."""

    response = api_client.get(
        f"/dictionaries/{category}"
    )

    assert response.status_code == 200

    assert len(response.json()) == count

    assert response.json() == get_dictionary(category)


def test_get_unknown_dictionary(api_client):
    """Перевірка відповіді HTTP 404."""

    response = api_client.get(
        "/dictionaries/unknown"
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Dictionary category not found"
    }


# ==========================================================
# 4. ПЕРЕВІРКА ДОКУМЕНТАЦІЇ OPENAPI
# ==========================================================

def test_dictionary_openapi(test_app):
    """Перевірка реєстрації маршрутів у Swagger."""

    paths = test_app.openapi()["paths"]

    assert "/dictionaries" in paths

    assert "/dictionaries/{category}" in paths

    assert (
        paths["/dictionaries"]["get"]["tags"]
        == ["Dictionaries"]
    )

    assert (
        "404"
        in paths["/dictionaries/{category}"]["get"]["responses"]
    )
