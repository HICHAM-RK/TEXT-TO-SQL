"""Retrieval evidence values that cannot carry complete raw rows."""

from dataclasses import dataclass
from enum import StrEnum


class EvidenceKind(StrEnum):
    """Approved classes of content that may support a Query Plan."""

    CATALOG = "catalog"
    SEMANTIC_DEFINITION = "semantic_definition"
    KNOWLEDGE_DOCUMENT = "knowledge_document"
    VERIFIED_QUERY = "verified_query"
    APPROVED_SAMPLE = "approved_sample"
    AGGREGATE_SUMMARY = "aggregate_summary"


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    """One versioned, displayable retrieval result."""

    reference_id: str
    kind: EvidenceKind
    owner_id: str
    version: str
    excerpt: str
    retrieval_reason: str
    relevance_score: float
    metadata: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class EvidenceBundle:
    """Workspace-scoped evidence selected for one candidate path."""

    bundle_id: str
    workspace_id: str
    references: tuple[EvidenceReference, ...]
