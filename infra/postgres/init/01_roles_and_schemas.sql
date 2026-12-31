-- Bootstrap least-privilege roles and isolated simulator schema for PostgreSQL 16
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app') THEN
    CREATE ROLE aether_app WITH LOGIN PASSWORD 'dev_aether_app_pw';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_app') THEN
    CREATE ROLE sim_app WITH LOGIN PASSWORD 'dev_sim_app_pw';
  END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS simulator AUTHORIZATION sim_app;
GRANT USAGE ON SCHEMA public TO aether_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA simulator TO sim_app;
