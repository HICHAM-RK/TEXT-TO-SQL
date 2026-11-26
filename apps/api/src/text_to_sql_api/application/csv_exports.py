"""Spreadsheet-safe serialization for bounded query results."""

from __future__ import annotations

import csv
from io import StringIO

from text_to_sql_api.application.contracts import QueryResult, ScalarValue

_FORMULA_MARKERS = ("=", "+", "-", "@")


def render_safe_csv(result: QueryResult) -> bytes:
    """Return a UTF-8 CSV whose string cells cannot become spreadsheet formulas."""

    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(result.columns)
    writer.writerows(tuple(_safe_cell(value) for value in row) for row in result.rows)
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def _safe_cell(value: ScalarValue) -> ScalarValue:
    if isinstance(value, str) and value.startswith(_FORMULA_MARKERS):
        return f"'{value}"
    return value


__all__ = ["render_safe_csv"]
