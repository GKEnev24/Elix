-- Least-privilege role the app connects as. Safe to run again.
--
-- Run it as the superuser on the elix database, passing the password on the
-- command line so it is never stored in a file:
--
--   psql -h localhost -U postgres -d elix -v app_password='...' -f migrations/sql/app_role.sql
--
-- The app's DATABASE_URL then uses elix_app; migrations keep using the
-- superuser through MIGRATION_DATABASE_URL.

\set ON_ERROR_STOP on

SELECT 'CREATE ROLE elix_app LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'elix_app') \gexec

-- may log in, nothing else
ALTER ROLE elix_app
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 30
    PASSWORD :'app_password';

-- only the elix database, no others (elix_test, postgres, template1...)
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', datname)
FROM pg_database WHERE datallowconn \gexec
GRANT CONNECT, TEMPORARY ON DATABASE elix TO elix_app;

-- can use the tables, cannot create or change them
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO elix_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO elix_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO elix_app;

-- the migration bookkeeping table is not the app's business
REVOKE ALL ON TABLE alembic_version FROM elix_app;

-- tables that future migrations create get the same rights
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO elix_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO elix_app;
