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

CREATE TABLE IF NOT EXISTS retrieval.index_records (
    record_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    owner_version TEXT NOT NULL,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding VECTOR(1024) NOT NULL,
    model_version TEXT NOT NULL,
    content_tsv TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('simple', content)
    ) STORED
);

CREATE INDEX IF NOT EXISTS retrieval_records_workspace_kind_idx
    ON retrieval.index_records (workspace_id, kind, model_version);
CREATE INDEX IF NOT EXISTS retrieval_records_owner_version_idx
    ON retrieval.index_records (owner_id, owner_version);
CREATE INDEX IF NOT EXISTS retrieval_records_content_tsv_idx
    ON retrieval.index_records USING GIN (content_tsv);
CREATE INDEX IF NOT EXISTS retrieval_records_embedding_hnsw_idx
    ON retrieval.index_records USING HNSW (embedding vector_cosine_ops);

SELECT format(
    'ALTER TABLE retrieval.index_records OWNER TO %I',
    :'retrieval_db_user'
) \gexec
REVOKE ALL ON retrieval.index_records FROM PUBLIC;
SQL

PGPASSWORD="${APP_DB_PASSWORD}" psql \
  --username "${APP_DB_USER}" \
  --dbname "${POSTGRES_DB}" \
  --set ON_ERROR_STOP=1 \
  --file /opt/text-to-sql/migrations/001-stage6-application-metadata.sql
