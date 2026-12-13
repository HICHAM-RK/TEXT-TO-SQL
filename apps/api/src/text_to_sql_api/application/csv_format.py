"""One delimiter decision for structural validation and DuckDB reads."""

import csv
import os
from itertools import islice
from pathlib import Path


def csv_delimiter(path: Path) -> str:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = stream.readline(65537)
    if len(header) > 65536:
        raise ValueError("CSV header exceeds 65536 characters")
    # Inspect the header only. Quoted punctuation in a data value is not a delimiter.
    candidates = []
    for delimiter in (",", ";", "\t", "|"):
        try:
            fields = next(csv.reader([header], delimiter=delimiter, strict=True))
        except (csv.Error, StopIteration):
            continue
        if len(fields) > 1:
            candidates.append(delimiter)
    if len(candidates) > 1:
        raise ValueError(
            "Ambiguous CSV delimiter in header; quote column names or use a comma delimiter"
        )
    return candidates[0] if candidates else ","


def import_sample(
    path: Path, delimiter: str, excluded: frozenset[int]
) -> tuple[tuple[str, ...], ...]:
    """Read only the bounded visible sample from the owned staged file."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        header = next(reader)
        visible = [i for i in range(len(header)) if i not in excluded][:12]
        if not visible:
            raise ValueError("This file has no fields available for preview")
        return (
            tuple(header[i][:160] for i in visible),
            *(tuple(row[i][:160] for i in visible) for row in islice(reader, 5)),
        )
