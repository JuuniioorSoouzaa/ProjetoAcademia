\set ON_ERROR_STOP on

BEGIN;
SELECT pg_advisory_xact_lock(432810601);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '001') AS applied \gset
\if :applied
\else
    \ir migrations/001_schema.sql
    INSERT INTO schema_migrations (version) VALUES ('001');
\endif

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '002') AS applied \gset
\if :applied
\else
    \ir migrations/002_catalog.sql
    INSERT INTO schema_migrations (version) VALUES ('002');
\endif

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '003') AS applied \gset
\if :applied
\else
    \ir migrations/003_units.sql
    INSERT INTO schema_migrations (version) VALUES ('003');
\endif

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '004') AS applied \gset
\if :applied
\else
    \ir migrations/004_web_accounts.sql
    INSERT INTO schema_migrations (version) VALUES ('004');
\endif

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '005') AS applied \gset
\if :applied
\else
    \ir migrations/005_email_verification_and_cpf.sql
    INSERT INTO schema_migrations (version) VALUES ('005');
\endif

SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '006') AS applied \gset
\if :applied
\else
    \ir migrations/006_password_resets.sql
    INSERT INTO schema_migrations (version) VALUES ('006');
\endif

COMMIT;
