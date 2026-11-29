#!/usr/bin/env bash
set -euo pipefail

for _ in {1..30}; do
  if docker compose exec -T postgres sh -c \
    'pg_isready --username "$POSTGRES_USER" --dbname "$POSTGRES_DB"' >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! docker compose exec -T postgres sh -c \
  'pg_isready --username "$POSTGRES_USER" --dbname "$POSTGRES_DB"' >/dev/null 2>&1; then
  echo "PostgreSQL did not become ready for application migrations" >&2
  exit 1
fi

docker compose exec -T postgres sh -c \
  'psql --username "$APP_DB_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 --file /opt/text-to-sql/migrations/001-stage6-application-metadata.sql'
