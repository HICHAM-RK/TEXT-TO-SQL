"""Workspace-owned bookmark of a completed query and its chart configuration."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class InsightChart:
    kind: Literal["bar", "line", "table"] = "bar"
    category: int = 0
    measure: int = 1
    offset: int = 0
    sort_column: int = -1
    descending: bool = False

    def __post_init__(self) -> None:
        if self.offset < 0 or self.sort_column < -1:
            raise ValueError("Invalid saved chart window.")


@dataclass(frozen=True, slots=True)
class InsightOrigin:
    question: str
    sql: str
    fingerprint: str
    revision: int
    catalog_version: str
    semantic_version: str
    policy_version: str
    tables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class InsightRun:
    revision: int
    fingerprint: str
    columns: tuple[str, ...]
    row_count: int
    truncated: bool
    duration_ms: int | None


@dataclass(frozen=True, slots=True)
class SavedInsight:
    insight_id: str
    workspace_id: str
    original_session: str
    current_session: str
    source_id: str
    source_name: str
    title: str
    description: str
    origin: InsightOrigin
    run: InsightRun
    chart: InsightChart
    retain_preview: bool
    points: tuple[tuple[str, float], ...]
    created_at: datetime
    updated_at: datetime
    refreshed_at: datetime | None = None
    version: int = 1
