"""Fail when a repository Markdown file points to a missing local target."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
IGNORED_PREFIXES = ("#", "http://", "https://", "mailto:")
IGNORED_DIRECTORIES = {".git", ".venv", "node_modules", "dist"}


def markdown_files() -> list[Path]:
    """Return repository Markdown files outside generated/dependency directories."""

    return sorted(
        path
        for path in REPOSITORY_ROOT.rglob("*.md")
        if not IGNORED_DIRECTORIES.intersection(path.relative_to(REPOSITORY_ROOT).parts)
    )


def broken_links(path: Path) -> list[str]:
    """Return missing local targets referenced by one Markdown file."""

    missing: list[str] = []
    for raw_target in LINK_PATTERN.findall(path.read_text(encoding="utf-8")):
        target = raw_target.strip().split(maxsplit=1)[0].strip("<>")
        if not target or target.startswith(IGNORED_PREFIXES):
            continue

        relative_target = unquote(target.split("#", maxsplit=1)[0])
        if relative_target and not (path.parent / relative_target).resolve().exists():
            missing.append(target)
    return missing


def main() -> int:
    """Check every local Markdown link and print actionable failures."""

    failures = [
        (path, target)
        for path in markdown_files()
        for target in broken_links(path)
    ]
    for path, target in failures:
        print(f"{path.relative_to(REPOSITORY_ROOT)}: missing local target: {target}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
