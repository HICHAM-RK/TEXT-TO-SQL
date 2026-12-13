"""Saved artifacts use completed, workspace-owned executions and opt-in chart retention."""

from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings


@pytest.mark.anyio
async def test_insight_retention_and_refresh_boundaries(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as c,
    ):
        upload = (
            await c.post(
                "workspaces/local/sources/csv",
                content=b"region,amount\nNorth,12\nWest,8\n",
                headers={"content-type": "text/csv", "x-filename": "sales.csv"},
            )
        ).json()
        source = "sources/" + upload["source"]["source_id"]
        binding = {"workspace_id": "local", "catalog_version": upload["catalog"]["version"]}
        await c.post(source + "/catalog/review", json=binding)

        async def post(path: str, data: dict[str, object]) -> httpx.Response:
            return await c.post(path, json=data, headers={"Idempotency-Key": uuid4().hex})

        sid = (
            await post(
                source + "/studio/validate",
                {**binding, "sql": "SELECT region, amount FROM uploaded_data ORDER BY amount DESC"},
            )
        ).json()["query"]["session"]["session_id"]

        async def execute(s: str) -> None:
            for cmd in ("approvals", "executions"):
                assert (
                    await post(f"query-sessions/{s}/{cmd}", {"workspace_id": "local"})
                ).is_success

        library = "workspaces/local/insights"
        ident = str(uuid4())
        body: dict[str, object] = {"insight_id": ident, "title": "Regions", "session": sid}
        url = library + "/" + ident
        assert (await post(library, body)).status_code == 409
        await execute(sid)
        saved = (await post(library, body)).json()
        assert saved["preview"] == [["North", 12], ["West", 8]]
        assert saved["record"]["points"] == []
        ordered = await post(
            library,
            {
                **body,
                "insight_id": str(uuid4()),
                "retain_preview": True,
                "chart": {"kind": "line", "sort_column": 1, "offset": 1},
            },
        )
        assert ordered.json()["preview"] == [["North", 12]]
        assert ordered.json()["record"]["points"] == [["North", 12]]
        assert saved["record"]["origin"]["tables"] == ["uploaded_data"]
        assert (await post(library, body)).json()["record"]["created_at"] == saved["record"][
            "created_at"
        ]
        assert (await post(library, {**body, "title": "Conflict"})).status_code == 409
        assert (await c.get(library, params={"search": "missing"})).json()["matched"] == 0
        assert (await c.get(url.replace("/local/", "/foreign/"))).status_code == 404
        assert (await c.get(url + "/rows", params={"version": 1})).json()["returned_count"] == 2
        assert "North" in (await c.get(url + "/export.csv", params={"version": 1})).text
        assert (
            await post(
                url + "/edit", {"version": 1, "title": "Revised", "description": "Reviewed note"}
            )
        ).json()["record"]["version"] == 2
        assert (await post(url + "/edit", {"version": 1, "title": "Stale"})).status_code == 409
        ready = await post(url + "/prepare", {"version": 2})
        assert ready.is_success
        sid2 = ready.json()["query"]["session"]["session_id"]
        assert sid2 != sid
        assert (await post(url + "/refresh", {"version": 2, "session": sid2})).status_code == 409
        assert (await c.get(url)).json()["record"]["current_session"] == sid
        await execute(sid2)
        refreshed = await post(url + "/refresh", {"version": 2, "session": sid2})
        assert refreshed.json()["record"]["original_session"] == sid
        assert refreshed.json()["record"]["current_session"] == sid2
        assert refreshed.json()["record"]["refreshed_at"]
        revised = await post(
            f"query-sessions/{sid}/sql-candidates",
            {"workspace_id": "local", "sql": "SELECT region FROM uploaded_data"},
        )
        assert revised.is_success
        other = library + "/" + ordered.json()["record"]["insight_id"]
        assert (await c.get(other)).json()["preview"] == [["North", 12]]
        assert (await c.get(other + "/rows?version=1")).status_code == 409
        assert (await c.get(other + "/export.csv?version=1")).status_code == 409
        assert (await c.delete(f"workspaces/local/history/{sid}")).status_code == 204
        assert (await c.get(url)).is_success
        assert (await post(source + "/deletion", {"workspace_id": "local"})).is_success
        assert (await post(url + "/prepare", {"version": 3})).status_code == 409
        assert (await c.get(url)).json()["record"] == refreshed.json()["record"]
        assert (await c.delete(url, params={"version": 1})).status_code == 409
        assert (await c.delete(url, params={"version": 3})).status_code == 204
        assert (await c.get(url)).status_code == 404
