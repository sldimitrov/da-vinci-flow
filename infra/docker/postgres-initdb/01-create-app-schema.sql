-- Creates the `app` schema that holds every application table
-- (spec 07 §2.1, §22). Django connects with search_path=app, so the schema
-- must exist before the first `migrate`; Django does not create it.
--
-- Run as a database superuser, connected to the application database:
--   * Docker: runs automatically the first time the data volume is created
--     (mounted into /docker-entrypoint-initdb.d by the db service in compose.yaml).
--   * CI: .github/workflows/ci.yml runs it before `migrate`.
--   * Local PostgreSQL install:
--       psql -U postgres -d da_vinci_flow -f infra/docker/postgres-initdb/01-create-app-schema.sql
--
-- Safe to run more than once.

CREATE SCHEMA IF NOT EXISTS app;

-- Also create it in template1, the database PostgreSQL copies for every new
-- database. Django's test runner creates a fresh test database on each run,
-- and this way it starts with the `app` schema too.
\connect template1
CREATE SCHEMA IF NOT EXISTS app;
