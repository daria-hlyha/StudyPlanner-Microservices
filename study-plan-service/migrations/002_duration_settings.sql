
-- StudyPlanner
-- Study Plan Service
-- Практична робота № 4
-- Персональні налаштування тривалості навчання

CREATE TABLE study_plan.duration_settings (
    user_id UUID NOT NULL,
    activity_type VARCHAR(20) NOT NULL,
    type_code VARCHAR(50) NOT NULL,
    duration_minutes SMALLINT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (
        user_id,
        activity_type,
        type_code
    ),

    CONSTRAINT chk_duration_activity_type
        CHECK (
            activity_type IN (
                'class_type',
                'session_type'
            )
        ),

    CONSTRAINT chk_duration_minutes
        CHECK (
            duration_minutes BETWEEN 1 AND 1440
        )
);
