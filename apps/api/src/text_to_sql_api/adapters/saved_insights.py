"""Versioned insight metadata using the configured application store."""

from psycopg.types.json import Jsonb
from pydantic import TypeAdapter

from text_to_sql_api.adapters.postgres_reviewed_queries import ReviewedQueryConnectionFactory
from text_to_sql_api.domain.saved_insight import SavedInsight

_codec = TypeAdapter(SavedInsight)


class MemoryInsights:
    def __init__(self) -> None:
        self._data: dict[tuple[str, str], SavedInsight] = {}

    async def list(self, workspace: str) -> list[SavedInsight]:
        return [v for (w, _), v in self._data.items() if w == workspace]

    async def get(self, workspace: str, insight_id: str) -> SavedInsight | None:
        return self._data.get((workspace, insight_id))

    async def write(self, value: SavedInsight, expected: int) -> bool:
        key = (value.workspace_id, value.insight_id)
        old = self._data.get(key)
        if (old.version if old else 0) != expected:
            return False
        self._data[key] = value
        return True

    async def delete(self, workspace: str, insight_id: str, expected: int) -> bool:
        old = self._data.get((workspace, insight_id))
        if old is None or old.version != expected:
            return False
        del self._data[(workspace, insight_id)]
        return True


class PostgresInsights:
    def __init__(self, connections: ReviewedQueryConnectionFactory) -> None:
        self._connections = connections

    async def list(self, workspace: str) -> list[SavedInsight]:
        async with self._connections() as conn:
            cur = await conn.execute(
                "SELECT payload FROM app_metadata.saved_insights WHERE workspace_id=%s",
                (workspace,),
            )
            return [_codec.validate_python(row[0]) for row in await cur.fetchall()]

    async def get(self, workspace: str, insight_id: str) -> SavedInsight | None:
        async with self._connections() as conn:
            cur = await conn.execute(
                "SELECT payload FROM app_metadata.saved_insights WHERE workspace_id=%s "
                "AND insight_id=%s",
                (workspace, insight_id),
            )
            row = await cur.fetchone()
            return _codec.validate_python(row[0]) if row else None

    async def write(self, value: SavedInsight, expected: int) -> bool:
        payload = Jsonb(_codec.dump_python(value, mode="json"))
        async with self._connections() as conn:
            if expected == 0:
                cur = await conn.execute(
                    """INSERT INTO app_metadata.saved_insights
                    (workspace_id,insight_id,version,payload) VALUES (%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING RETURNING version""",
                    (value.workspace_id, value.insight_id, value.version, payload),
                )
            else:
                cur = await conn.execute(
                    """UPDATE app_metadata.saved_insights SET version=%s,payload=%s
                    WHERE workspace_id=%s AND insight_id=%s AND version=%s RETURNING version""",
                    (value.version, payload, value.workspace_id, value.insight_id, expected),
                )
            return await cur.fetchone() is not None

    async def delete(self, workspace: str, insight_id: str, expected: int) -> bool:
        async with self._connections() as conn:
            cur = await conn.execute(
                """DELETE FROM app_metadata.saved_insights WHERE workspace_id=%s
                    AND insight_id=%s AND version=%s RETURNING version""",
                (workspace, insight_id, expected),
            )
            return await cur.fetchone() is not None
