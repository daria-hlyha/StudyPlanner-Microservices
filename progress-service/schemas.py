from datetime import date, datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


# Погоджені статуси навчальних завдань
TaskStatus = Literal["not_started", "in_progress", "completed", "postponed"]

STATUS_LABELS = {
    "not_started": "Не розпочато",
    "in_progress": "У процесі",
    "completed": "Завершено",
    "postponed": "Відкладено",
}


# ---------- Завдання ----------

class TaskCreate(BaseModel):
    task_id: UUID = Field(description="UUID завдання, створений Study Plan Service")
    plan_id: Optional[UUID] = Field(default=None, description="UUID навчального плану")
    module_id: Optional[UUID] = Field(default=None, description="UUID навчального модуля")
    subject_id: Optional[UUID] = Field(default=None, description="UUID навчальної дисципліни")
    task_type: Optional[str] = Field(default=None, max_length=50, description="Тип завдання")
    task_number: Optional[int] = Field(default=None, gt=0, description="Номер завдання")
    title: str = Field(min_length=1, max_length=255, description="Назва завдання")

    model_config = {
        "json_schema_extra": {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440001",
                "plan_id": "550e8400-e29b-41d4-a716-446655440003",
                "module_id": "550e8400-e29b-41d4-a716-446655440004",
                "subject_id": "550e8400-e29b-41d4-a716-446655440005",
                "task_type": "practical_work",
                "task_number": 3,
                "title": "Реалізація Progress Service",
            }
        }
    }


class TaskUpdate(BaseModel):
    plan_id: Optional[UUID] = None
    module_id: Optional[UUID] = None
    subject_id: Optional[UUID] = None
    task_type: Optional[str] = Field(default=None, max_length=50)
    task_number: Optional[int] = Field(default=None, gt=0)
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)

    model_config = {
        "json_schema_extra": {"example": {"title": "Нова назва завдання", "module_id": None}}
    }


class StatusUpdate(BaseModel):
    status: TaskStatus = Field(description="not_started | in_progress | completed | postponed")

    model_config = {"json_schema_extra": {"example": {"status": "completed"}}}


class TaskOut(BaseModel):
    task_id: UUID
    user_id: UUID
    plan_id: Optional[UUID]
    module_id: Optional[UUID]
    subject_id: Optional[UUID]
    task_type: Optional[str]
    task_number: Optional[int]
    title: str
    status: TaskStatus
    status_label: str
    status_updated_at: datetime
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class StatusHistoryOut(BaseModel):
    history_id: int
    task_id: UUID
    old_status: Optional[str]
    new_status: str
    changed_at: datetime


# ---------- Прогрес ----------

class ProgressOut(BaseModel):
    scope: Literal["plan", "module", "user"]
    scope_id: UUID
    total_tasks: int
    not_started: int
    in_progress: int
    completed: int
    postponed: int
    progress_percent: float


class StatusChangeResult(BaseModel):
    task: TaskOut
    module_progress: Optional[ProgressOut]
    plan_progress: Optional[ProgressOut]


# ---------- Навчальні цілі ----------

class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    plan_id: Optional[UUID] = Field(default=None, description="Ціль лише для одного плану")
    module_id: Optional[UUID] = Field(default=None, description="Ціль лише для одного модуля")
    target_count: int = Field(gt=0, le=10000, description="Скільки завдань потрібно завершити")
    start_date: Optional[date] = Field(default=None, description="За замовчуванням — сьогодні")
    end_date: date

    @model_validator(mode="after")
    def check_dates(self):
        start = self.start_date or date.today()
        if self.end_date < start:
            raise ValueError("end_date must not be earlier than start_date")
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "title": "Виконати 10 завдань за тиждень",
                "plan_id": "550e8400-e29b-41d4-a716-446655440003",
                "target_count": 10,
                "start_date": "2026-11-30",
                "end_date": "2026-12-06",
            }
        }
    }


class GoalUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    target_count: Optional[int] = Field(default=None, gt=0, le=10000)
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    model_config = {"json_schema_extra": {"example": {"target_count": 12}}}


class GoalOut(BaseModel):
    goal_id: UUID
    user_id: UUID
    title: str
    plan_id: Optional[UUID]
    module_id: Optional[UUID]
    target_count: int
    start_date: date
    end_date: date
    completed_count: int
    achievement_percent: float
    goal_status: Literal["achieved", "in_progress", "not_achieved"]
    created_at: datetime
    updated_at: datetime


class UserSummaryOut(BaseModel):
    user_id: UUID
    overall: ProgressOut
    plans: List[ProgressOut]
    goals_total: int
    goals_achieved: int
