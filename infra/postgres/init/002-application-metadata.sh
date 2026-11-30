#!/usr/bin/env bash
set -euo pipefail

PGPASSWORD="${APP_DB_PASSWORD}" psql \
  --host /var/run/postgresql \
  --username "${APP_DB_USER}" \
  --dbname "${POSTGRES_DB}" \
  --set ON_ERROR_STOP=1 \
  --file /opt/text-to-sql/migrations/001-stage6-application-metadata.sql
