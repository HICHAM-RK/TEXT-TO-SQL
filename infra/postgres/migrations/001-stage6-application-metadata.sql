CREATE TABLE IF NOT EXISTS app_metadata.csv_sources (
    source_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('reviewing', 'active', 'disabled')),
    catalog_version TEXT NOT NULL,
    snapshot JSONB NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS csv_sources_workspace_updated_idx
    ON app_metadata.csv_sources (workspace_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS app_metadata.query_sessions (
    session_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    source_id TEXT,
    state TEXT NOT NULL,
    candidate_revision INTEGER NOT NULL CHECK (candidate_revision >= 0),
    snapshot JSONB NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

ALTER TABLE app_metadata.query_sessions ADD COLUMN IF NOT EXISTS history_hidden BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS query_sessions_workspace_updated_idx
    ON app_metadata.query_sessions (workspace_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS app_metadata.command_claims (
    workspace_id TEXT NOT NULL,
    key_hash CHAR(64) NOT NULL CHECK (key_hash ~ '^[0-9a-f]{64}$'),
    request_fingerprint CHAR(64) NOT NULL
        CHECK (request_fingerprint ~ '^[0-9a-f]{64}$'),
    command_kind TEXT NOT NULL CHECK (command_kind IN ('start', 'revise_sql', 'approve')),
    session_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('in_flight', 'unknown', 'completed', 'rejected')),
    rejection_type TEXT,
    rejection_message TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (workspace_id, key_hash),
    CHECK (
        (status IN ('in_flight', 'unknown', 'completed')
            AND rejection_type IS NULL AND rejection_message IS NULL)
        OR (status = 'rejected'
            AND rejection_type IS NOT NULL AND rejection_message IS NOT NULL)
    )
);

ALTER TABLE app_metadata.command_claims
    DROP CONSTRAINT IF EXISTS command_claims_status_check;
ALTER TABLE app_metadata.command_claims
    ADD CONSTRAINT command_claims_status_check
    CHECK (status IN ('in_flight', 'unknown', 'completed', 'rejected'));
ALTER TABLE app_metadata.command_claims
    DROP CONSTRAINT IF EXISTS command_claims_check;
ALTER TABLE app_metadata.command_claims
    ADD CONSTRAINT command_claims_check CHECK (
        (status IN ('in_flight', 'unknown', 'completed')
            AND rejection_type IS NULL AND rejection_message IS NULL)
        OR (status = 'rejected'
            AND rejection_type IS NOT NULL AND rejection_message IS NOT NULL)
    );

CREATE INDEX IF NOT EXISTS command_claims_session_idx
    ON app_metadata.command_claims (workspace_id, session_id, created_at);

CREATE TABLE IF NOT EXISTS app_metadata.execution_claims (
    workspace_id TEXT NOT NULL,
    key_hash CHAR(64) NOT NULL CHECK (key_hash ~ '^[0-9a-f]{64}$'),
    request_fingerprint CHAR(64) NOT NULL
        CHECK (request_fingerprint ~ '^[0-9a-f]{64}$'),
    session_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('in_flight', 'unknown', 'completed', 'rejected')),
    execution_id TEXT,
    rejection_type TEXT,
    rejection_message TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (workspace_id, key_hash),
    CHECK (
        (status = 'in_flight'
            AND rejection_type IS NULL AND rejection_message IS NULL)
        OR (status = 'unknown' AND execution_id IS NOT NULL
            AND rejection_type IS NULL AND rejection_message IS NULL)
        OR (status = 'completed' AND execution_id IS NOT NULL
            AND rejection_type IS NULL AND rejection_message IS NULL)
        OR (status = 'rejected'
            AND rejection_type IS NOT NULL AND rejection_message IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS execution_claims_session_idx
    ON app_metadata.execution_claims (workspace_id, session_id, created_at);

CREATE TABLE IF NOT EXISTS app_metadata.audit_events (
    event_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    actor_type TEXT NOT NULL CHECK (actor_type IN ('user', 'system')),
    kind TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    source_id TEXT,
    candidate_fingerprint CHAR(64),
    catalog_version TEXT,
    semantic_version TEXT,
    policy_version TEXT,
    execution_id TEXT,
    status TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS audit_events_session_order_idx
    ON app_metadata.audit_events (session_id, occurred_at, event_id);

CREATE TABLE IF NOT EXISTS app_metadata.progress_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    display_message TEXT NOT NULL,
    artifact_reference TEXT,
    occurred_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS progress_events_session_order_idx
    ON app_metadata.progress_events (workspace_id, session_id, event_id);

CREATE TABLE IF NOT EXISTS app_metadata.feedback (
    feedback_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('correct', 'incorrect', 'needs_correction')),
    corrected_meaning TEXT,
    corrected_sql TEXT,
    key_hash CHAR(64) NOT NULL CHECK (key_hash ~ '^[0-9a-f]{64}$'),
    request_fingerprint CHAR(64) NOT NULL
        CHECK (request_fingerprint ~ '^[0-9a-f]{64}$'),
    source_id TEXT,
    candidate_fingerprint CHAR(64),
    catalog_version TEXT,
    semantic_version TEXT,
    policy_version TEXT,
    audit_recorded BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (workspace_id, key_hash),
    CHECK (
        (source_id IS NULL AND candidate_fingerprint IS NULL
            AND catalog_version IS NULL AND semantic_version IS NULL
            AND policy_version IS NULL)
        OR (source_id IS NOT NULL AND candidate_fingerprint IS NOT NULL
            AND catalog_version IS NOT NULL AND semantic_version IS NOT NULL
            AND policy_version IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS feedback_session_idx
    ON app_metadata.feedback (workspace_id, session_id, created_at);

CREATE TABLE IF NOT EXISTS app_metadata.review_candidates (
    review_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    feedback_id TEXT NOT NULL UNIQUE
        REFERENCES app_metadata.feedback (feedback_id) ON DELETE CASCADE,
    session_id TEXT NOT NULL,
    corrected_meaning TEXT,
    corrected_sql TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (corrected_meaning IS NOT NULL OR corrected_sql IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS review_candidates_pending_idx
    ON app_metadata.review_candidates (workspace_id, status, created_at, review_id);

CREATE TABLE IF NOT EXISTS app_metadata.saved_insights (
    workspace_id TEXT NOT NULL,
    insight_id TEXT NOT NULL,
    version BIGINT NOT NULL CHECK (version > 0),
    payload JSONB NOT NULL,
    PRIMARY KEY (workspace_id, insight_id)
);
