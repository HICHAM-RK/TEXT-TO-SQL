"""SQL Studio contracts on a real approved CSV and its execution boundary."""

from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.api.main import create_app
from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage
from text_to_sql_api.config import Settings


@pytest.mark.anyio
async def test_manual_review_is_source_bound_and_reads_only_after_approval(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path, query_max_rows=2))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        upload = (
            await client.post(
                "workspaces/local/sources/csv",
                content=b"region,amount\nNorth,10\nWest,20\nSouth,30\n",
                headers={"content-type": "text/csv", "x-filename": "sales.csv"},
            )
        ).json()
        source = "sources/" + upload["source"]["source_id"]
        binding = {"workspace_id": "local", "catalog_version": upload["catalog"]["version"]}
        await client.post(source + "/catalog/review", json=binding)

        async def validate(
            sql: str, workspace: str = "local", version: str = binding["catalog_version"]
        ) -> httpx.Response:
            return await client.post(
                source + "/studio/validate",
                json={"workspace_id": workspace, "catalog_version": version, "sql": sql},
                headers={"Idempotency-Key": uuid4().hex},
            )

        sql = "SELECT region, amount FROM uploaded_data ORDER BY amount"
        assert (await validate(sql, "foreign")).status_code == 404
        assert (await validate(sql, version="stale")).status_code == 409
        for rejected in (
            "DROP TABLE uploaded_data",
            "UPDATE uploaded_data SET amount=0",
            "DELETE FROM uploaded_data",
            "ALTER TABLE uploaded_data ADD x INT",
            "INSERT INTO uploaded_data VALUES ('a',0)",
            sql + "; " + sql,
            "SELECT region FROM unapproved",
            "SELECT region FROM",
            "SELECT * FROM uploaded_data",
            "SELECT random() FROM uploaded_data",
        ):
            response = await validate(rejected)
            if response.status_code == 200:
                assert response.json()["query"]["validation"]["disposition"] == "rejected"
            else:
                assert response.status_code == 422
        review = await validate(sql)
        assert review.status_code == 200
        body = review.json()
        assert body["max_rows"] == 2
        query = body["query"]
        assert query["candidate"]["sql"] == sql
        assert query["plan"]["relation_names"] == ["uploaded_data"]
        assert query["validation"]["disposition"] == "passed"
        assert "North" not in review.text
        session = "query-sessions/" + query["session"]["session_id"]

        async def command(name: str) -> httpx.Response:
            return await client.post(
                session + "/" + name,
                json={"workspace_id": "local"},
                headers={"Idempotency-Key": uuid4().hex},
            )

        assert (await command("executions")).status_code == 409
        assert (await command("approvals")).status_code == 200
        result = (await command("executions")).json()
        assert result["result_summary"]["is_truncated"]
        assert result["result_summary"]["row_count"] == 2
        assert (await command("executions")).status_code == 409


@pytest.mark.anyio
async def test_studio_assistant_uses_structural_context_and_only_returns_proposals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(
        Settings(
            environment="test", csv_upload_root=tmp_path, ai_provider="ollama", ai_model="test"
        )
    )
    tasks: list[ModelTask] = []

    async def complete(self: object, task: ModelTask) -> ModelResponse:
        tasks.append(task)
        return ModelResponse(
            content='{"sql":"SELECT region FROM uploaded_data LIMIT 3","explanation":"Limited."}',
            usage=ModelUsage(1, 1),
        )

    monkeypatch.setattr("text_to_sql_api.adapters.http_models.HttpModelProvider.complete", complete)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        upload = (
            await client.post(
                "workspaces/local/sources/csv",
                content=b"region,amount\nPrivateValue,7\n",
                headers={"content-type": "text/csv", "x-filename": "sales.csv"},
            )
        ).json()
        source = "sources/" + upload["source"]["source_id"]
        binding = {"workspace_id": "local", "catalog_version": upload["catalog"]["version"]}
        await client.post(source + "/catalog/review", json=binding)

        async def ask(action: str, prompt: str, sql: str, model: bool = False) -> httpx.Response:
            return await client.post(
                source + "/studio/assist",
                json={
                    **binding,
                    "sql": sql,
                    "action": action,
                    "prompt": prompt,
                    "use_model": model,
                },
            )

        sql = "SELECT region FROM uploaded_data"
        assert (await ask("explain", "", sql)).json()["sql"] == ""
        assert "LIMIT 3" in (await ask("modify", "Limit to 3 rows", sql)).json()["sql"]
        assert "WHERE" in (await ask("modify", "Filter region = West", sql)).json()["sql"]
        assert "SELECT" in (await ask("fix", "", "SELEC region FROM uploaded_data")).json()["sql"]
        assert (await ask("optimize", "", sql)).json()["explanation"]
        assert (await ask("generate", "unsupported", "")).status_code == 422
        assert (await ask("modify", "Limit to 3 rows", sql, True)).json()["sql"].endswith("LIMIT 3")
        assert len(tasks) == 1
        assert "PrivateValue" not in str(tasks)
        assert "uploaded_data" in tasks[0].evidence.references[0].excerpt
