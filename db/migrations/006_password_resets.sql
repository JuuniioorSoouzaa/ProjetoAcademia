ALTER TABLE web_accounts ADD COLUMN session_version bigint NOT NULL DEFAULT 0;

CREATE TABLE password_resets (
    account_id bigint PRIMARY KEY REFERENCES web_accounts (id) ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    requested_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    CHECK (expires_at > requested_at)
);
