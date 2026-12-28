CREATE TABLE IF NOT EXISTS auth_accounts (
    id BIGSERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS auth_accounts_created_at_idx ON auth_accounts (created_at);

-- Short-lived capabilities issued only after an authenticated, CSRF-checked
-- browser request. The companion redeems each code once over HTTPS.
CREATE TABLE IF NOT EXISTS powerbi_launch_codes (
    code_hash CHAR(64) PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES auth_accounts (id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS powerbi_launch_codes_expires_at_idx
    ON powerbi_launch_codes (expires_at);
