CREATE SCHEMA IF NOT EXISTS bj_memory;

CREATE TABLE IF NOT EXISTS bj_memory.configuration (
    singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    embedding_model TEXT NOT NULL,
    embedding_revision TEXT NOT NULL,
    embedding_dimensions INTEGER NOT NULL CHECK (embedding_dimensions > 0)
);

-- Upgrade the initial development schema without replacing its existing configuration.
ALTER TABLE bj_memory.configuration ADD COLUMN IF NOT EXISTS embedding_revision TEXT
NOT NULL DEFAULT 'd13954661f83248295ba75c1ed411eef3b7b936e';

CREATE TABLE IF NOT EXISTS bj_memory.sessions (
    learner_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (learner_id, session_id)
);

-- This row is both immutable input history and the durable background job.
CREATE TABLE IF NOT EXISTS bj_memory.interactions (
    sequence BIGSERIAL PRIMARY KEY,
    learner_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    interaction_id TEXT NOT NULL,
    messages JSONB NOT NULL,
    payload_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ,
    UNIQUE (learner_id, interaction_id),
    FOREIGN KEY (learner_id, session_id) REFERENCES bj_memory.sessions (learner_id, session_id)
);

CREATE INDEX IF NOT EXISTS memory_job_queue
ON bj_memory.interactions (next_attempt_at, sequence) WHERE status = 'pending';

CREATE INDEX IF NOT EXISTS memory_learner_order
ON bj_memory.interactions (learner_id, sequence);

CREATE INDEX IF NOT EXISTS memory_session_history
ON bj_memory.interactions (learner_id, session_id, sequence);

-- Immutable source messages plus these offsets permit resumable long-input processing.
ALTER TABLE bj_memory.interactions
ADD COLUMN IF NOT EXISTS next_message_index INTEGER NOT NULL DEFAULT 0 CHECK (next_message_index >= 0),
ADD COLUMN IF NOT EXISTS next_char_offset INTEGER NOT NULL DEFAULT 0 CHECK (next_char_offset >= 0),
ADD COLUMN IF NOT EXISTS chunks_processed INTEGER NOT NULL DEFAULT 0 CHECK (chunks_processed >= 0),
ADD COLUMN IF NOT EXISTS processing_char_budget INTEGER CHECK (processing_char_budget > 0),
ADD COLUMN IF NOT EXISTS total_attempts INTEGER NOT NULL DEFAULT 0 CHECK (total_attempts >= 0);
