#!/usr/bin/env bash
set -euo pipefail

task_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
task_container="text-to-sql-contract-${RANDOM}-${RANDOM}"
task_password="$(openssl rand -hex 24)"

cleanup_contract_database() {
  docker rm --force "${task_container}" >/dev/null 2>&1 || true
}
trap cleanup_contract_database EXIT

docker run --detach --rm \
  --name "${task_container}" \
  --env POSTGRES_DB=text_to_sql_contract \
  --env POSTGRES_USER=text_to_sql_contract_app \
  --env POSTGRES_PASSWORD="${task_password}" \
  --publish 127.0.0.1::5432 \
  postgres:16-alpine >/dev/null

for _ in {1..30}; do
  if docker exec "${task_container}" pg_isready \
    --username text_to_sql_contract_app \
    --dbname text_to_sql_contract >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! docker exec "${task_container}" pg_isready \
  --username text_to_sql_contract_app \
  --dbname text_to_sql_contract >/dev/null 2>&1; then
  docker logs "${task_container}"
  exit 1
fi

task_port="$(docker port "${task_container}" 5432/tcp | awk -F: 'NR == 1 { print $NF }')"
export TEXT_TO_SQL_TEST_APP_DSN="postgresql://text_to_sql_contract_app:${task_password}@127.0.0.1:${task_port}/text_to_sql_contract"

cd "${task_root}"
uv run --project apps/api pytest apps/api/tests apps/api/tests_postgres
