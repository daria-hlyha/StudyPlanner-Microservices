
"""
Схеми відповідей предметних довідників
Study Plan Service.
"""

from schemas.common import ResponseSchema


# ==========================================================
# 1. ЕЛЕМЕНТ ДОВІДНИКА
# ==========================================================

class DictionaryItem(ResponseSchema):
    """Окреме значення предметного довідника."""

    code: str

    label: str


# ==========================================================
# 2. СПІЛЬНА СХЕМА ВСІХ ДОВІДНИКІВ
# ==========================================================

class DictionariesResponse(ResponseSchema):
    """Відповідь із усіма предметними довідниками."""

    plan_type: list[DictionaryItem]

    assessment_type: list[DictionaryItem]

    class_type: list[DictionaryItem]

    education_format: list[DictionaryItem]

    task_type: list[DictionaryItem]

    session_type: list[DictionaryItem]

    event_type: list[DictionaryItem]
