
"""
Pydantic-схеми зв'язків навчальних планів із дисциплінами.
"""

from uuid import UUID

from schemas.common import (
    BaseSchema,
    PaginatedResponse
)

from schemas.plans import PlanSubjectItem


# ==========================================================
# 1. ДОДАВАННЯ ДИСЦИПЛІНИ ДО ПЛАНУ
# ==========================================================

class PlanSubjectCreate(BaseSchema):
    """Вхідні дані для створення зв'язку."""

    subject_id: UUID


# ==========================================================
# 2. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

PlanSubjectResponse = PlanSubjectItem

PlanSubjectListResponse = PaginatedResponse[
    PlanSubjectResponse
]
