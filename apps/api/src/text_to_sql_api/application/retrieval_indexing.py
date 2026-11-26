"""Policy-enforcing application boundary for retrieval index mutations."""

from text_to_sql_api.application.ports import RetrievalStore
from text_to_sql_api.semantic import (
    SemanticPackage,
    VerifiedQueryArtifact,
    semantic_package_to_index_records,
    verified_query_to_index_record,
)


class RetrievalIndexingService:
    """Allow only approved typed artifacts to cross into retrieval storage."""

    def __init__(self, store: RetrievalStore) -> None:
        self._store = store

    async def index_semantic_package(self, package: SemanticPackage) -> None:
        """Validate, classify, and index one approved semantic package."""

        await self._store.upsert(semantic_package_to_index_records(package))

    async def index_verified_query(self, artifact: VerifiedQueryArtifact) -> None:
        """Validate, classify, and index one human-reviewed query."""

        await self._store.upsert((verified_query_to_index_record(artifact),))

    async def remove_version(
        self,
        *,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        """Remove one artifact version without crossing workspace boundaries."""

        await self._store.delete_owner_version(workspace_id, owner_id, version)
