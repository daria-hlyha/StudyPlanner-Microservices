
-- =========================================================
-- МІГРАЦІЯ 004
-- Початкова синхронізація навчальних завдань
-- з Progress Service через Transactional Outbox
-- =========================================================

INSERT INTO study_plan.event_outbox (
    event_id,
    event_type,
    event_version,
    source,
    data
)

SELECT
    gen_random_uuid(),

    'study_plan.task.created',

    1,

    'study-plan-service',

    jsonb_build_object(
        'task_id', t.id,
        'user_id', t.user_id,
        'plan_id', COALESCE(m.plan_id, t.plan_id),
        'module_id', t.module_id,
        'subject_id', COALESCE(m.subject_id, t.subject_id),
        'task_type', t.task_type,
        'task_number', t.task_number,
        'title', t.title
    )

FROM study_plan.study_tasks AS t

LEFT JOIN study_plan.study_modules AS m
    ON m.id = t.module_id

ORDER BY t.created_at, t.id;
