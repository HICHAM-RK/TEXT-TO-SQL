#!/usr/bin/env bash
set -euo pipefail

required_variables=(
  APP_DB_USER
  APP_DB_PASSWORD
  RETRIEVAL_DB_USER
  RETRIEVAL_DB_PASSWORD
)

for variable_name in "${required_variables[@]}"; do
  if [[ -z "${!variable_name:-}" ]]; then
    echo "Missing required database bootstrap variable: ${variable_name}" >&2
    exit 1
  fi
done

psql --username "${POSTGRES_USER}" --dbname "${POSTGRES_DB}" --set ON_ERROR_STOP=1 \
  --set app_db_user="${APP_DB_USER}" \
  --set app_db_password="${APP_DB_PASSWORD}" \
  --set retrieval_db_user="${RETRIEVAL_DB_USER}" \
  --set retrieval_db_password="${RETRIEVAL_DB_PASSWORD}" <<'SQL'
CREATE EXTENSION IF NOT EXISTS vector;

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'app_db_user', :'app_db_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_db_user') \gexec

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'retrieval_db_user', :'retrieval_db_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'retrieval_db_user') \gexec

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

SELECT format('CREATE SCHEMA IF NOT EXISTS app_metadata AUTHORIZATION %I', :'app_db_user') \gexec
SELECT format('CREATE SCHEMA IF NOT EXISTS retrieval AUTHORIZATION %I', :'retrieval_db_user') \gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'app_db_user') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'retrieval_db_user') \gexec
SELECT format('GRANT USAGE ON SCHEMA public TO %I', :'retrieval_db_user') \gexec
SQL
