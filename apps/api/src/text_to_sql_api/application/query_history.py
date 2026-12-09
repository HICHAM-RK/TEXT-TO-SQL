"""Row-free projection of authoritative query sessions for the local workspace."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HistoryRecord:
    session_id: str
    source_id: str
    state: str
    question: str
    sql: str
    updated_at: datetime
    catalog_version: str | None

    @property
    def kind(self) -> str:
        if self.sql and re.fullmatch(r"SQL Studio · [0-9a-f]{64}", self.question):
            return "SQL Studio"
        return "AI Analysis"

    @property
    def title(self) -> str:
        if self.kind == "SQL Studio":
            return " ".join(self.sql.split())[:100]
        return self.question


class HistoryReader(Protocol):
    async def history(self, workspace_id: str) -> list[HistoryRecord]: ...

    async def hide_history(self, workspace_id: str, session_id: str) -> bool: ...
