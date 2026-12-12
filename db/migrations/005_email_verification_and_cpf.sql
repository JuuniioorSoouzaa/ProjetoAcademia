ALTER TABLE students ADD COLUMN cpf varchar(11) UNIQUE CHECK (cpf ~ '^[0-9]{11}$');

ALTER TABLE web_accounts ADD COLUMN email_verified_at timestamptz;

CREATE TABLE email_verifications (
    email varchar(120) PRIMARY KEY CHECK (email <> '' AND email = lower(btrim(email))),
    challenge_id text NOT NULL,
    code_hash text NOT NULL,
    sent_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    attempts smallint NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    verified_at timestamptz,
    CHECK (expires_at > sent_at)
);

CREATE INDEX email_verifications_expiry_idx ON email_verifications (expires_at);

CREATE TABLE welcome_emails (
    account_id bigint PRIMARY KEY REFERENCES web_accounts (id),
    message text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    sent_at timestamptz
);
