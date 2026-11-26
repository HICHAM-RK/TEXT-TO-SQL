"""Evidence indexing and retrieval."""

from text_to_sql_api.retrieval.deterministic import DeterministicEmbeddingProvider
from text_to_sql_api.retrieval.evaluation import (
    RetrievalCaseResult,
    RetrievalEvaluationCase,
    RetrievalEvaluationError,
    RetrievalEvaluationReport,
    load_retrieval_evaluation_cases,
    render_retrieval_evaluation_report,
    run_retrieval_evaluation,
)
from text_to_sql_api.retrieval.in_memory import InMemoryHybridRetrievalStore

__all__ = [
    "DeterministicEmbeddingProvider",
    "InMemoryHybridRetrievalStore",
    "RetrievalCaseResult",
    "RetrievalEvaluationCase",
    "RetrievalEvaluationError",
    "RetrievalEvaluationReport",
    "load_retrieval_evaluation_cases",
    "render_retrieval_evaluation_report",
    "run_retrieval_evaluation",
]
