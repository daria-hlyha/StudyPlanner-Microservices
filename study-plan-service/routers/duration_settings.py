
"""
REST API-маршрути персональних налаштувань
тривалості навчальних занять та сесій.
"""

from fastapi import APIRouter, Query

from dependencies import CurrentUserId

from schemas.common import ErrorResponse

from schemas.duration_settings import (
    ActivityType,
    DurationSettingsUpdate,
    DurationSettingsResponse
)

from services import duration_settings as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/duration-settings",
    tags=["Duration Settings"],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Authentication required"
        },
        503: {
            "model": ErrorResponse,
            "description": "Service unavailable"
        }
    }
)


# ==========================================================
# 2. ОТРИМАННЯ НАЛАШТУВАНЬ
# ==========================================================

@router.get(
    "",
    response_model=DurationSettingsResponse,
    summary="Отримання налаштувань тривалості"
)
def read_duration_settings(
    user_id: CurrentUserId
):
    """Отримання стандартних і персональних налаштувань."""

    return service.get_duration_settings(
        user_id=user_id
    )


# ==========================================================
# 3. ЗБЕРЕЖЕННЯ НАЛАШТУВАНЬ
# ==========================================================

@router.put(
    "",
    response_model=DurationSettingsResponse,
    summary="Збереження налаштувань тривалості"
)
def update_duration_settings(
    data: DurationSettingsUpdate,
    user_id: CurrentUserId
):
    """Збереження або оновлення переданих налаштувань."""

    return service.update_duration_settings(
        user_id=user_id,
        data=data
    )



# ==========================================================
# 4. ВІДНОВЛЕННЯ СТАНДАРТНИХ НАЛАШТУВАНЬ
# ==========================================================

@router.delete(
    "",
    response_model=DurationSettingsResponse,
    summary="Відновлення стандартних налаштувань"
)
def reset_duration_settings(
    user_id: CurrentUserId,

    activity_type: ActivityType | None = Query(
        default=None,
        description="Категорія навчальної активності"
    )
):
    """Відновлення всіх налаштувань або окремої категорії."""

    return service.reset_duration_settings(
        user_id=user_id,
        activity_type=activity_type
    )
