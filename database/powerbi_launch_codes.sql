-- Additive migration for an existing AuthSphere PostgreSQL database.
-- This does not alter auth_accounts or existing account data.
CREATE TABLE IF NOT EXISTS powerbi_launch_codes (
    code_hash CHAR(64) PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES auth_accounts (id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS powerbi_launch_codes_expires_at_idx
    ON powerbi_launch_codes (expires_at);
