"""Architecture tests for framework-independent domain and port seams."""

import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "text_to_sql_api"
FORBIDDEN_IMPORT_ROOTS = {
    "boto3",
    "botocore",
    "duckdb",
    "fastapi",
    "pgvector",
    "pydantic",
    "sqlalchemy",
    "strands",
}


def test_domain_and_ports_do_not_import_framework_or_provider_sdks() -> None:
    paths = [*sorted((SOURCE_ROOT / "domain").glob("*.py")), SOURCE_ROOT / "application/ports.py"]

    violations = [
        f"{path.name}: {import_root}"
        for path in paths
        for import_root in _import_roots(path)
        if import_root in FORBIDDEN_IMPORT_ROOTS
    ]

    assert violations == []


def _import_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.partition(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.partition(".")[0])
    return roots
