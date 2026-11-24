"""Safe CSV result export behavior."""

from text_to_sql_api.application.contracts import QueryResult
from text_to_sql_api.application.csv_exports import render_safe_csv


def test_export_prefixes_spreadsheet_formula_markers() -> None:
    result = QueryResult(
        columns=("region", "value"),
        rows=(
            ("=2+3", 10),
            ("+cmd", 20),
            ("-1+1", 30),
            ("@sum", 40),
            ("North", 50),
        ),
        is_truncated=False,
    )

    exported = render_safe_csv(result).decode("utf-8-sig")

    assert "'=2+3,10" in exported
    assert "'+cmd,20" in exported
    assert "'-1+1,30" in exported
    assert "'@sum,40" in exported
    assert "North,50" in exported
