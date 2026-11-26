"""Process-local lifecycle registry for immutable semantic package versions."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from text_to_sql_api.semantic import SemanticPackage


class SemanticVersionConflictError(ValueError):
    """A semantic version was reused for different immutable content."""


class SemanticPackageNotFoundError(LookupError):
    """The requested workspace-owned semantic version does not exist."""


class SemanticPackageRegistry:
    """Create, approve, and resolve workspace-scoped semantic versions."""

    def __init__(self) -> None:
        self._packages: dict[tuple[str, str, str], SemanticPackage] = {}

    def register(self, package: SemanticPackage) -> SemanticPackage:
        """Register one draft or already-approved immutable package idempotently."""

        key = _key(package)
        existing = self._packages.get(key)
        if existing is not None and existing != package:
            raise SemanticVersionConflictError(
                "A semantic version cannot be reused for different content"
            )
        self._packages[key] = package
        return package

    def approve(
        self,
        *,
        workspace_id: str,
        definition_set_id: str,
        version: str,
        approved_at: datetime,
    ) -> SemanticPackage:
        """Approve one registered draft without changing its immutable content."""

        package = self.get(
            workspace_id=workspace_id,
            definition_set_id=definition_set_id,
            version=version,
        )
        approved = replace(
            package,
            definition_set=package.definition_set.approve(approved_at=approved_at),
        )
        self._packages[_key(approved)] = approved
        return approved

    def get(
        self,
        *,
        workspace_id: str,
        definition_set_id: str,
        version: str,
    ) -> SemanticPackage:
        """Resolve one exact semantic version inside its workspace."""

        package = self._packages.get((workspace_id, definition_set_id, version))
        if package is None:
            raise SemanticPackageNotFoundError("Semantic package version was not found")
        return package


def _key(package: SemanticPackage) -> tuple[str, str, str]:
    definition_set = package.definition_set
    return (
        definition_set.workspace_id,
        definition_set.definition_set_id,
        definition_set.version,
    )
