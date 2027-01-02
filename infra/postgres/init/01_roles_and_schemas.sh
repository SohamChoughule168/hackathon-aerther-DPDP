#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v aether_pw="${AETHER_APP_PASSWORD:-dev_aether_app_pw}" \
  -v sim_pw="${SIM_APP_PASSWORD:-dev_sim_app_pw}" <<-'EOSQL'
SELECT format('CREATE ROLE aether_app WITH LOGIN PASSWORD %L', :'aether_pw')
WHERE NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app')
\gexec

SELECT format('ALTER ROLE aether_app WITH PASSWORD %L', :'aether_pw')
WHERE EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app')
\gexec

SELECT format('CREATE ROLE sim_app WITH LOGIN PASSWORD %L', :'sim_pw')
WHERE NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_app')
\gexec

SELECT format('ALTER ROLE sim_app WITH PASSWORD %L', :'sim_pw')
WHERE EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_pw')
\gexec

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM sim_app;
GRANT USAGE ON SCHEMA public TO aether_app;

CREATE SCHEMA IF NOT EXISTS simulator AUTHORIZATION sim_app;
REVOKE ALL ON SCHEMA simulator FROM PUBLIC;
REVOKE ALL ON SCHEMA simulator FROM aether_app;
GRANT USAGE, CREATE ON SCHEMA simulator TO sim_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA simulator GRANT ALL ON TABLES TO sim_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA simulator REVOKE ALL ON TABLES FROM aether_app;
EOSQL