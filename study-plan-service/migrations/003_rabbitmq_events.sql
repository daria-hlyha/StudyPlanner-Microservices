
-- =========================================================
-- МІГРАЦІЯ 003
-- Асинхронна міжсервісна взаємодія через RabbitMQ
-- =========================================================


-- =========================================================
-- 1. ВИХІДНІ ПОДІЇ (TRANSACTIONAL OUTBOX)
-- =========================================================

CREATE TABLE study_plan.event_outbox (

    sequence_id BIGINT
        GENERATED ALWAYS AS IDENTITY
        UNIQUE NOT NULL,

    event_id UUID PRIMARY KEY,

    event_type VARCHAR(100) NOT NULL,

    event_version INTEGER NOT NULL DEFAULT 1,

    source VARCHAR(100) NOT NULL,

    data JSONB NOT NULL,

    occurred_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    published_at TIMESTAMPTZ,

    attempts INTEGER NOT NULL DEFAULT 0,

    last_error TEXT,

    next_attempt_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT event_outbox_version_check
        CHECK (event_version > 0),

    CONSTRAINT event_outbox_attempts_check
        CHECK (attempts >= 0),

    CONSTRAINT event_outbox_data_check
        CHECK (jsonb_typeof(data) = 'object')

);


-- Індекс неопублікованих подій

CREATE INDEX idx_event_outbox_pending
    ON study_plan.event_outbox (
        sequence_id
    )
    WHERE published_at IS NULL;


-- =========================================================
-- 2. ЖУРНАЛ ОБРОБЛЕНИХ ВХІДНИХ ПОДІЙ
-- =========================================================

CREATE TABLE study_plan.processed_events (

    event_id UUID PRIMARY KEY,

    event_type VARCHAR(100) NOT NULL,

    source VARCHAR(100) NOT NULL,

    processed_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);


CREATE INDEX idx_processed_events_type
    ON study_plan.processed_events (
        event_type,
        processed_at
    );
