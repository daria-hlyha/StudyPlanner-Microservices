from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from psycopg import errors
from psycopg.rows import dict_row

from database import get_connection
from events import publish_status_changed
from progress_calc import achievement_percent, goal_status, progress_percent
from schemas import (
    STATUS_LABELS,
    GoalCreate,
    GoalOut,
    GoalUpdate,
    ProgressOut,
    StatusChangeResult,
    StatusHistoryOut,
    StatusUpdate,
    TaskCreate,
    TaskOut,
    TaskStatus,
    TaskUpdate,
    UserSummaryOut,
)
from auth_client import check_plan_access
from security import CurrentUserId


router = APIRouter()

TASK_COLUMNS = """
    task_id, user_id, plan_id, module_id, subject_id, task_type, task_number,
    title, status, status_updated_at, completed_at, created_at, updated_at
"""

GOAL_COLUMNS = """
    goal_id, user_id, title, plan_id, module_id, target_count,
    start_date, end_date, created_at, updated_at
"""

PROTECTED = {
    401: {"description": "Відсутній, некоректний або прострочений токен"},
    404: {"description": "Запис не знайдено або він належить іншому користувачу"},
}


# ---------- Допоміжні функції ----------

def task_out(row: dict) -> dict:
    return {**row, "status_label": STATUS_LABELS[row["status"]]}


# Отримання завдання лише поточного користувача (чужі записи -> 404)
def get_own_task(cursor, task_id: UUID, user_id: UUID) -> dict:
    cursor.execute(
        f"SELECT {TASK_COLUMNS} FROM progress.tasks WHERE task_id = %s AND user_id = %s",
        (task_id, user_id),
    )
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return row


def get_own_goal(cursor, goal_id: UUID, user_id: UUID) -> dict:
    cursor.execute(
        f"SELECT {GOAL_COLUMNS} FROM progress.goals WHERE goal_id = %s AND user_id = %s",
        (goal_id, user_id),
    )
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    return row


# Чиї дані показувати для навчального плану (ПЗ № 4, спільний доступ).
# Власник бачить свої завдання. Інший користувач бачить прогрес чужого плану,
# лише якщо Auth Service підтверджує право перегляду (viewer / commenter).
# Без права доступу повертаються лише власні дані (для чужого плану — порожні).
# Змінювати статуси та цілі може тільки власник: ці маршрути фільтрують за user_id.
def plan_reader_id(cursor, plan_id: UUID, user_id: UUID) -> UUID:
    cursor.execute(
        "SELECT user_id FROM progress.tasks WHERE plan_id = %s "
        "ORDER BY (user_id = %s) DESC LIMIT 1",
        (plan_id, user_id),
    )
    row = cursor.fetchone()
    if row is None or row["user_id"] == user_id:
        return user_id

    owner_id = row["user_id"]
    access = check_plan_access(plan_id, user_id, owner_id)
    return owner_id if access["can_view"] else user_id


# Підрахунок завдань користувача за статусами для плану, модуля або всіх завдань.
# Кожне завдання враховується один раз; прогрес плану включає завдання з модулями і без.
def count_progress(cursor, user_id: UUID, scope: str, scope_id: UUID) -> dict:
    sql = """
        SELECT
            COUNT(*)                                        AS total_tasks,
            COUNT(*) FILTER (WHERE status = 'not_started')  AS not_started,
            COUNT(*) FILTER (WHERE status = 'in_progress')  AS in_progress,
            COUNT(*) FILTER (WHERE status = 'completed')    AS completed,
            COUNT(*) FILTER (WHERE status = 'postponed')    AS postponed
        FROM progress.tasks
        WHERE user_id = %s
    """
    params = [user_id]
    if scope == "plan":
        sql += " AND plan_id = %s"
        params.append(scope_id)
    elif scope == "module":
        sql += " AND module_id = %s"
        params.append(scope_id)

    cursor.execute(sql, params)
    row = cursor.fetchone()
    return {
        "scope": scope,
        "scope_id": scope_id,
        **row,
        "progress_percent": progress_percent(row["completed"], row["total_tasks"]),
    }


# Досягнення цілі: завдання, завершені в період цілі (у межах плану або модуля, якщо задано)
def goal_out(cursor, goal: dict) -> dict:
    sql = """
        SELECT COUNT(*) AS completed_count
        FROM progress.tasks
        WHERE user_id = %s
          AND status = 'completed'
          AND completed_at::date BETWEEN %s AND %s
    """
    params = [goal["user_id"], goal["start_date"], goal["end_date"]]
    if goal["plan_id"] is not None:
        sql += " AND plan_id = %s"
        params.append(goal["plan_id"])
    if goal["module_id"] is not None:
        sql += " AND module_id = %s"
        params.append(goal["module_id"])

    cursor.execute(sql, params)
    completed = cursor.fetchone()["completed_count"]
    return {
        **goal,
        "completed_count": completed,
        "achievement_percent": achievement_percent(completed, goal["target_count"]),
        "goal_status": goal_status(completed, goal["target_count"], goal["end_date"]),
    }


# ---------- 1. Відстеження завдань і модулів ----------

@router.post(
    "/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Завдання"],
    summary="Додати завдання до відстеження",
    responses={**PROTECTED, 409: {"description": "Завдання вже відстежується"}},
)
def create_task(task: TaskCreate, user_id: CurrentUserId):
    try:
        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO progress.tasks
                        (task_id, user_id, plan_id, module_id, subject_id,
                         task_type, task_number, title)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING {TASK_COLUMNS}
                    """,
                    (task.task_id, user_id, task.plan_id, task.module_id,
                     task.subject_id, task.task_type, task.task_number, task.title),
                )
                row = cursor.fetchone()
                cursor.execute(
                    """
                    INSERT INTO progress.status_history (task_id, old_status, new_status)
                    VALUES (%s, NULL, %s)
                    """,
                    (row["task_id"], row["status"]),
                )
        return task_out(row)
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Task is already tracked")


@router.get(
    "/tasks",
    response_model=List[TaskOut],
    tags=["Завдання"],
    summary="Список власних завдань з фільтрацією",
    responses={401: PROTECTED[401]},
    description="З параметром plan_id повертає також завдання спільного плану, "
                "якщо Auth Service надав користувачу право перегляду.",
)
def list_tasks(
    user_id: CurrentUserId,
    plan_id: Optional[UUID] = Query(default=None),
    module_id: Optional[UUID] = Query(default=None),
    subject_id: Optional[UUID] = Query(default=None),
    status_filter: Optional[TaskStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            reader_id = plan_reader_id(cursor, plan_id, user_id) if plan_id else user_id

            conditions, params = ["user_id = %s"], [reader_id]
            for column, value in (("plan_id", plan_id), ("module_id", module_id),
                                  ("subject_id", subject_id), ("status", status_filter)):
                if value is not None:
                    conditions.append(f"{column} = %s")
                    params.append(value)

            sql = (f"SELECT {TASK_COLUMNS} FROM progress.tasks WHERE "
                   + " AND ".join(conditions)
                   + " ORDER BY created_at, task_id LIMIT %s OFFSET %s")
            params += [limit, offset]
            cursor.execute(sql, params)
            return [task_out(row) for row in cursor.fetchall()]


@router.get(
    "/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Завдання"],
    summary="Отримати завдання",
    responses=PROTECTED,
)
def get_task(task_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            return task_out(get_own_task(cursor, task_id, user_id))


@router.patch(
    "/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Завдання"],
    summary="Оновити дані завдання (план, модуль, назва)",
    responses=PROTECTED,
)
def update_task(task_id: UUID, update: TaskUpdate, user_id: CurrentUserId):
    changes = update.model_dump(exclude_unset=True)
    if "title" in changes and changes["title"] is None:
        raise HTTPException(status_code=422, detail="title must not be null")

    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            row = get_own_task(cursor, task_id, user_id)
            if changes:
                assignments = ", ".join(f"{column} = %s" for column in changes)
                cursor.execute(
                    f"""
                    UPDATE progress.tasks SET {assignments}, updated_at = now()
                    WHERE task_id = %s AND user_id = %s
                    RETURNING {TASK_COLUMNS}
                    """,
                    (*changes.values(), task_id, user_id),
                )
                row = cursor.fetchone()
            return task_out(row)


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Завдання"],
    summary="Прибрати завдання з відстеження",
    responses=PROTECTED,
)
def delete_task(task_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM progress.tasks WHERE task_id = %s AND user_id = %s",
                (task_id, user_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- 3. Статуси завдань ----------

@router.patch(
    "/tasks/{task_id}/status",
    response_model=StatusChangeResult,
    tags=["Статуси"],
    summary="Змінити статус завдання та перерахувати прогрес",
    responses=PROTECTED,
)
def change_status(task_id: UUID, update: StatusUpdate, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            old = get_own_task(cursor, task_id, user_id)
            changed = old["status"] != update.status

            if changed:
                # completed_at встановлюється при завершенні та очищується при повторному відкритті
                cursor.execute(
                    f"""
                    UPDATE progress.tasks
                    SET status = %s,
                        status_updated_at = now(),
                        completed_at = CASE WHEN %s THEN now() ELSE NULL END,
                        updated_at = now()
                    WHERE task_id = %s AND user_id = %s
                    RETURNING {TASK_COLUMNS}
                    """,
                    (update.status, update.status == "completed", task_id, user_id),
                )
                row = cursor.fetchone()
                cursor.execute(
                    """
                    INSERT INTO progress.status_history (task_id, old_status, new_status)
                    VALUES (%s, %s, %s)
                    """,
                    (task_id, old["status"], update.status),
                )
            else:
                row = old

            module_progress = (count_progress(cursor, user_id, "module", row["module_id"])
                               if row["module_id"] else None)
            plan_progress = (count_progress(cursor, user_id, "plan", row["plan_id"])
                             if row["plan_id"] else None)

    if changed:
        publish_status_changed(
            row, old["status"],
            module_progress["progress_percent"] if module_progress else None,
            plan_progress["progress_percent"] if plan_progress else None,
        )

    return {"task": task_out(row), "module_progress": module_progress,
            "plan_progress": plan_progress}


@router.get(
    "/tasks/{task_id}/history",
    response_model=List[StatusHistoryOut],
    tags=["Статуси"],
    summary="Історія змін статусу завдання",
    responses=PROTECTED,
)
def task_history(task_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            get_own_task(cursor, task_id, user_id)
            cursor.execute(
                """
                SELECT history_id, task_id, old_status, new_status, changed_at
                FROM progress.status_history
                WHERE task_id = %s
                ORDER BY changed_at, history_id
                """,
                (task_id,),
            )
            return cursor.fetchall()


# ---------- 2. Оцінка прогресу ----------

@router.get(
    "/progress/plans/{plan_id}",
    response_model=ProgressOut,
    tags=["Прогрес"],
    summary="Прогрес навчального плану",
    responses={401: PROTECTED[401]},
)
def plan_progress(plan_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            reader_id = plan_reader_id(cursor, plan_id, user_id)
            return count_progress(cursor, reader_id, "plan", plan_id)


@router.get(
    "/progress/plans/{plan_id}/modules",
    response_model=List[ProgressOut],
    tags=["Прогрес"],
    summary="Прогрес кожного модуля плану",
    responses={401: PROTECTED[401]},
)
def plan_modules_progress(plan_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            reader_id = plan_reader_id(cursor, plan_id, user_id)
            cursor.execute(
                """
                SELECT DISTINCT module_id FROM progress.tasks
                WHERE user_id = %s AND plan_id = %s AND module_id IS NOT NULL
                ORDER BY module_id
                """,
                (reader_id, plan_id),
            )
            modules = [row["module_id"] for row in cursor.fetchall()]
            return [count_progress(cursor, reader_id, "module", m) for m in modules]


@router.get(
    "/progress/modules/{module_id}",
    response_model=ProgressOut,
    tags=["Прогрес"],
    summary="Прогрес навчального модуля",
    responses={401: PROTECTED[401]},
)
def module_progress(module_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            return count_progress(cursor, user_id, "module", module_id)


@router.get(
    "/progress/me",
    response_model=UserSummaryOut,
    tags=["Прогрес"],
    summary="Загальний прогрес поточного користувача",
    responses={401: PROTECTED[401]},
)
def my_summary(user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            overall = count_progress(cursor, user_id, "user", user_id)

            cursor.execute(
                """
                SELECT DISTINCT plan_id FROM progress.tasks
                WHERE user_id = %s AND plan_id IS NOT NULL ORDER BY plan_id
                """,
                (user_id,),
            )
            plans = [count_progress(cursor, user_id, "plan", r["plan_id"])
                     for r in cursor.fetchall()]

            cursor.execute(
                f"SELECT {GOAL_COLUMNS} FROM progress.goals WHERE user_id = %s",
                (user_id,),
            )
            goals = [goal_out(cursor, g) for g in cursor.fetchall()]

    return {
        "user_id": user_id,
        "overall": overall,
        "plans": plans,
        "goals_total": len(goals),
        "goals_achieved": sum(1 for g in goals if g["goal_status"] == "achieved"),
    }


# ---------- Навчальні цілі ----------

@router.post(
    "/goals",
    response_model=GoalOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Цілі"],
    summary="Створити навчальну ціль",
    responses={401: PROTECTED[401]},
)
def create_goal(goal: GoalCreate, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                f"""
                INSERT INTO progress.goals
                    (user_id, title, plan_id, module_id, target_count, start_date, end_date)
                VALUES (%s, %s, %s, %s, %s, COALESCE(%s::date, CURRENT_DATE), %s)
                RETURNING {GOAL_COLUMNS}
                """,
                (user_id, goal.title, goal.plan_id, goal.module_id,
                 goal.target_count, goal.start_date, goal.end_date),
            )
            return goal_out(cursor, cursor.fetchone())


@router.get(
    "/goals",
    response_model=List[GoalOut],
    tags=["Цілі"],
    summary="Власні цілі з відсотком досягнення",
    responses={401: PROTECTED[401]},
)
def list_goals(user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                f"SELECT {GOAL_COLUMNS} FROM progress.goals WHERE user_id = %s ORDER BY created_at",
                (user_id,),
            )
            return [goal_out(cursor, g) for g in cursor.fetchall()]


@router.get(
    "/goals/{goal_id}",
    response_model=GoalOut,
    tags=["Цілі"],
    summary="Отримати ціль",
    responses=PROTECTED,
)
def get_goal(goal_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            return goal_out(cursor, get_own_goal(cursor, goal_id, user_id))


@router.patch(
    "/goals/{goal_id}",
    response_model=GoalOut,
    tags=["Цілі"],
    summary="Оновити ціль",
    responses=PROTECTED,
)
def update_goal(goal_id: UUID, update: GoalUpdate, user_id: CurrentUserId):
    changes = {k: v for k, v in update.model_dump(exclude_unset=True).items() if v is not None}

    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            goal = get_own_goal(cursor, goal_id, user_id)
            start = changes.get("start_date", goal["start_date"])
            end = changes.get("end_date", goal["end_date"])
            if end < start:
                raise HTTPException(status_code=422,
                                    detail="end_date must not be earlier than start_date")
            if changes:
                assignments = ", ".join(f"{column} = %s" for column in changes)
                cursor.execute(
                    f"""
                    UPDATE progress.goals SET {assignments}, updated_at = now()
                    WHERE goal_id = %s AND user_id = %s
                    RETURNING {GOAL_COLUMNS}
                    """,
                    (*changes.values(), goal_id, user_id),
                )
                goal = cursor.fetchone()
            return goal_out(cursor, goal)


@router.delete(
    "/goals/{goal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Цілі"],
    summary="Видалити ціль",
    responses=PROTECTED,
)
def delete_goal(goal_id: UUID, user_id: CurrentUserId):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM progress.goals WHERE goal_id = %s AND user_id = %s",
                (goal_id, user_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Goal not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
