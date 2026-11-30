
"""
REST API-маршрути предметних довідників
Study Plan Service.
"""

from fastapi import APIRouter

from dictionaries import (
    get_dictionary,
    get_all_dictionaries
)

from schemas.common import ErrorResponse

from schemas.dictionaries import (
    DictionaryItem,
    DictionariesResponse
)


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/dictionaries",
    tags=["Dictionaries"]
)


# ==========================================================
# 2. ОТРИМАННЯ ВСІХ ДОВІДНИКІВ
# ==========================================================

@router.get(
    "",
    response_model=DictionariesResponse,
    summary="Отримання всіх довідників"
)
def read_dictionaries():
    """Повернення всіх предметних довідників."""

    return get_all_dictionaries()


# ==========================================================
# 3. ОТРИМАННЯ ОКРЕМОГО ДОВІДНИКА
# ==========================================================

@router.get(
    "/{category}",
    response_model=list[DictionaryItem],
    summary="Отримання окремого довідника",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Dictionary category not found"
        }
    }
)
def read_dictionary(category: str):
    """Повернення значень вибраної категорії."""

    return get_dictionary(category)
