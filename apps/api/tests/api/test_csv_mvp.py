"""CSV collection lifecycle and analytical values from independent synthetic fixtures."""

import asyncio
import json
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings

FIXTURES = Path(__file__).parents[1] / "fixtures" / "csv_mvp"


@pytest.mark.anyio
async def test_four_table_import_review_revision_and_known_join(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        collections = "workspaces/data-team/sources"

        async def send(url: str, path: Path, filename: str | None = None) -> httpx.Response:
            return await client.post(
                url,
                content=await asyncio.to_thread(path.read_bytes),
                headers={"Content-Type": "text/csv", "X-Filename": filename or path.name},
            )

        customers = (
            await send(
                collections + "/csv", FIXTURES / "related/customers.csv", "Customer List.csv"
            )
        ).json()
        assert customers["files"][0]["original_name"] == "Customer List.csv"
        assert customers["files"][0]["relation_name"] == "customer_list"
        source_id = customers["source"]["source_id"]
        base = collections + "/" + source_id
        by_source = "sources/" + source_id
        table = customers["files"][0]["table_id"]
        url = base + "/tables/" + table
        version = customers["catalog"]["version"]
        preview = base + "/files/" + customers["files"][0]["upload_id"] + "/preview"
        sample = await client.get(preview, params={"version": version})
        assert sample.json()[1:] == [["1", "North"], ["2", "South"], ["3", "West"]]
        assert (
            await client.get(preview.replace("data-team", "other"), params={"version": version})
        ).status_code == 404
        renamed = await client.post(
            url + "/rename", json={"catalog_version": version, "name": "customers"}
        )
        assert renamed.is_success
        assert renamed.json()["files"][0]["table_id"] == table
        assert (
            await client.post(url + "/remove", json={"catalog_version": version})
        ).status_code == 409
        source = renamed.json()
        for filename in ["orders.csv", "products.csv", "order_items.csv"]:
            response = await send(base + "/csv-files", FIXTURES / "related" / filename)
            assert response.is_success
            source = response.json()
        assert len(source["files"]) == 4
        expected = json.loads((FIXTURES / "expected.json").read_text())
        assert source["files"][-1]["row_count"] == expected["related_lines"]
        assert (await client.get("workspaces/other/sources")).json() == []
        assert (await client.get(collections)).json()[0]["source"]["source_id"] == source_id
        binding = {"workspace_id": "data-team", "catalog_version": source["catalog"]["version"]}
        review = await client.post(
            by_source + "/catalog/review",
            json={
                **binding,
                "approved_relationship_ids": [
                    r["proposal_id"] for r in source["relationship_proposals"]
                ],
            },
        )
        assert review.is_success, review.text

        orders_file = next(file for file in source["files"] if file["relation_name"] == "orders")
        profile_url = f"{base}/tables/{orders_file['table_id']}/profile"
        params = {"version": binding["catalog_version"], "field": "customer_id"}
        measured = await client.get(profile_url, params=params)
        assert measured.json() == {"rows_examined": 3, "null_count": 0, "distinct_non_null": 2}
        assert (
            await client.get(profile_url.replace("data-team", "other"), params=params)
        ).status_code == 404
        assert (
            await client.get(profile_url, params={**params, "version": version})
        ).status_code == 409
        order_link = next(
            link
            for link in source["relationship_proposals"]
            if link["left_relation"] == "customers" and link["right_relation"] == "orders"
        )
        assert order_link["evidence"] == {
            "left_non_null": 3,
            "left_distinct": 3,
            "right_non_null": 3,
            "right_distinct": 2,
            "shared_distinct": 2,
        }

        sql = """SELECT customers.region, SUM(products.unit_price * order_items.quantity) AS revenue
               FROM customers JOIN orders ON customers.customer_id = orders.customer_id
               JOIN order_items ON orders.order_id = order_items.order_id
               JOIN products ON order_items.product_id = products.product_id
               GROUP BY customers.region ORDER BY customers.region"""

        async def command(path: str, data: dict[str, object]) -> httpx.Response:
            return await client.post(path, json=data, headers={"Idempotency-Key": uuid4().hex})

        result = await command(by_source + "/studio/validate", {**binding, "sql": sql})
        assert result.is_success, result.text
        query = result.json()["query"]
        assert query["validation"]["disposition"] == "passed", query["validation"]
        session = "query-sessions/" + query["session"]["session_id"]
        for action in ["approvals", "executions"]:
            assert (await command(session + "/" + action, {"workspace_id": "data-team"})).is_success
        rows = (
            await client.get(session + "/results", params={"workspace_id": "data-team"})
        ).json()["rows"]
        assert {k: float(v) for k, v in rows} == expected["related"]

        from text_to_sql_api.adapters.http_models import HttpModelProvider
        from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage

        async def generate(provider: HttpModelProvider, task: ModelTask) -> ModelResponse:
            assert provider.connection.model == "selected-test-model"
            assert "Approved join" in task.evidence.references[0].excerpt
            return ModelResponse(json.dumps({"decision": "query", "sql": sql}), ModelUsage(4, 5))

        monkeypatch.setattr(HttpModelProvider, "complete", generate)
        profile = await client.put(
            "settings/ai-providers",
            json={
                "provider": "ollama",
                "model": "selected-test-model",
            },
        )
        assert profile.is_success
        generated = await command(
            "query-sessions",
            {
                "workspace_id": "data-team",
                "source_id": source_id,
                "use_model": True,
                "question": "Calculate unit price times quantity by region.",
            },
        )
        assert generated.json()["session"]["state"] == "awaiting_approval", generated.text
        generated_session = "query-sessions/" + generated.json()["session"]["session_id"]
        for action in ("approvals", "executions"):
            assert (
                await command(generated_session + "/" + action, {"workspace_id": "data-team"})
            ).is_success
        model_rows = (
            await client.get(generated_session + "/results", params={"workspace_id": "data-team"})
        ).json()["rows"]
        assert {k: float(v) for k, v in model_rows} == expected["related"]

        asked = await command(
            "query-sessions",
            {
                "workspace_id": "data-team",
                "source_id": source_id,
                "question": "What is the total quantity by region?",
            },
        )
        assert asked.is_success, asked.text
        analysis = asked.json()
        assert analysis["session"]["state"] == "awaiting_approval", analysis
        assert {ref["kind"] for ref in analysis["evidence"]["references"]} == {"catalog"}
        analysis_session = "query-sessions/" + analysis["session"]["session_id"]
        for action in ["approvals", "executions"]:
            assert (
                await command(analysis_session + "/" + action, {"workspace_id": "data-team"})
            ).is_success
        answer = await client.get(
            analysis_session + "/results", params={"workspace_id": "data-team"}
        )
        assert answer.json()["rows"] == [["North", 7], ["South", 3]]
        followup = await command(
            "query-sessions",
            {
                "workspace_id": "data-team",
                "source_id": source_id,
                "question": "Now by product?",
                "parent_session_id": analysis["session"]["session_id"],
            },
        )
        assert followup.is_success, followup.text
        child = followup.json()
        assert child["session"]["state"] == "awaiting_approval", child
        assert child["resolved_question"] == "What is the total quantity by product"
        assert child["question"] == "Now by product?"
        assert child["approval"] is None
        child_path = "query-sessions/" + child["session"]["session_id"]
        for action in ["approvals", "executions"]:
            assert (
                await command(child_path + "/" + action, {"workspace_id": "data-team"})
            ).is_success
        answer = await client.get(child_path + "/results", params={"workspace_id": "data-team"})
        assert answer.json()["rows"] == [["Notebook", 4], ["Pen", 6]]

        ambiguous = await command(
            "query-sessions",
            {"workspace_id": "data-team", "source_id": source_id, "question": "Count customer_id"},
        )
        assert ambiguous.json()["session"]["state"] == "needs_clarification"
        assert ambiguous.json()["candidate"] is None

        insight_id = str(uuid4())
        library = "workspaces/data-team/insights"
        saved = await command(
            library,
            {
                "insight_id": insight_id,
                "title": "Items by product",
                "session": child["session"]["session_id"],
                "retain_preview": True,
            },
        )
        assert saved.is_success
        assert saved.json()["preview"] == [["Notebook", 4], ["Pen", 6]]
        bad = await send(
            url + "/replacement/csv?version=" + binding["catalog_version"],
            FIXTURES / "difficult/invalid.csv",
        )
        assert bad.status_code == 422
        assert (
            await client.get(by_source + "/catalog", params={"workspace_id": "data-team"})
        ).json()["catalog"]["version"] == binding["catalog_version"]
        replaced = await send(
            url + "/replacement/csv?version=" + binding["catalog_version"],
            FIXTURES / "difficult/customers.csv",
        )
        assert replaced.is_success
        changed = replaced.json()
        assert changed["source"]["status"] == "reviewing"
        assert changed["files"][0]["table_id"] == table
        assert changed["files"][0]["upload_id"] != customers["files"][0]["upload_id"]
        assert (await client.post(by_source + "/catalog/review", json=binding)).status_code == 409
        insight_path = f"{library}/{insight_id}"
        refresh = await command(insight_path + "/prepare", {"version": 1})
        assert refresh.status_code == 409
        historical = await client.get(insight_path)
        assert (
            historical.json()["record"]["origin"]["catalog_version"] == binding["catalog_version"]
        )
        assert historical.json()["preview"] == saved.json()["preview"]
        removed = await client.post(
            url + "/remove", json={"catalog_version": changed["catalog"]["version"]}
        )
        assert removed.is_success
        assert len(removed.json()["files"]) == 3


@pytest.mark.anyio
async def test_large_csv_filtered_window_and_cte_return_known_results(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        payload = "entry_id,amount\n" + "".join(f"{i},{i * 3}\n" for i in range(50_000))
        imported = await client.post(
            "workspaces/scale/sources/csv",
            content=payload.encode(),
            headers={"Content-Type": "text/csv", "X-Filename": "ledger.csv"},
        )
        assert imported.is_success
        source = imported.json()
        assert source["files"][0]["row_count"] == 50_000
        base = "sources/" + source["source"]["source_id"]
        binding = {"workspace_id": "scale", "catalog_version": source["catalog"]["version"]}
        assert (await client.post(base + "/catalog/review", json=binding)).is_success
        sql = """WITH recent AS (
            SELECT entry_id, amount FROM ledger WHERE entry_id >= 49996
        ) SELECT entry_id, SUM(amount) OVER (ORDER BY entry_id) AS running_total
          FROM recent ORDER BY entry_id"""
        review = await client.post(
            base + "/studio/validate",
            json={**binding, "sql": sql},
            headers={"Idempotency-Key": uuid4().hex},
        )
        assert review.is_success, review.text
        query = review.json()["query"]
        assert query["validation"]["disposition"] == "passed", query["validation"]
        session = "query-sessions/" + query["session"]["session_id"]
        for action in ("approvals", "executions"):
            response = await client.post(
                session + "/" + action,
                json={"workspace_id": "scale"},
                headers={"Idempotency-Key": uuid4().hex},
            )
            assert response.is_success
        rows = (await client.get(session + "/results", params={"workspace_id": "scale"})).json()
        assert rows["rows"] == [[49996, 149988], [49997, 299979], [49998, 449973], [49999, 599970]]


@pytest.mark.anyio
async def test_active_append_and_competing_revisions(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        index = "workspaces/change/sources"
        headers = {"Content-Type": "text/csv", "X-Filename": "values.csv"}
        data = b"value\n12\n"
        source = (await client.post(index + "/csv", content=data, headers=headers)).json()
        source_id = source["source"]["source_id"]
        base = f"{index}/{source_id}"
        version = source["catalog"]["version"]
        table = source["files"][0]["table_id"]
        reviewed = await client.post(
            f"sources/{source_id}/catalog/review",
            json={"workspace_id": "change", "catalog_version": version},
        )
        assert reviewed.is_success
        append_path = base + "/csv-files?version=" + version
        headers["X-Filename"] = "more.csv"
        duplicate = await client.post(append_path, content=data, headers=headers)
        assert duplicate.status_code == 422
        assert await asyncio.to_thread(lambda: len(list(tmp_path.rglob("*.csv")))) == 1
        added = await client.post(append_path, content=b"label\nBlue\n", headers=headers)
        assert added.is_success
        catalog = added.json()
        assert catalog["source"]["status"] == "reviewing"
        assert catalog["catalog"]["version"] != version
        edit_path = f"{base}/tables/{table}/rename"
        assert (
            await client.post(edit_path, json={"name": "stale", "catalog_version": version})
        ).status_code == 409
        edits = await asyncio.gather(
            *(
                client.post(
                    edit_path, json={"name": name, "catalog_version": catalog["catalog"]["version"]}
                )
                for name in ("red", "green")
            )
        )
        assert sorted(r.status_code for r in edits) == [200, 409]
        winner = next(r.json() for r in edits if r.is_success)
        assert (await client.get(index)).json() == [winner]
        assert await asyncio.to_thread(lambda: len(list(tmp_path.rglob("*.csv")))) == 2


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("filename", "table"), [("products.csv", "products"), ("select.csv", "select")]
)
async def test_first_csv_uses_filename_in_approved_sql(
    tmp_path: Path, filename: str, table: str
) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        upload = await client.post(
            "workspaces/team/sources/csv",
            content=b"product,unit_price\nPen,2.50\nNotebook,6.00\n",
            headers={"Content-Type": "text/csv", "X-Filename": filename},
        )
        assert upload.status_code == 201
        source = upload.json()
        assert source["files"][0]["original_name"] == filename
        assert source["files"][0]["relation_name"] == table
        source_id = source["source"]["source_id"]
        binding = {"workspace_id": "team", "catalog_version": source["catalog"]["version"]}
        assert (await client.post(f"sources/{source_id}/catalog/review", json=binding)).is_success
        prepared = await client.post(
            "query-sessions",
            json={
                "workspace_id": "team",
                "source_id": source_id,
                "question": "What is the average unit price?",
            },
            headers={"Idempotency-Key": uuid4().hex},
        )
        analysis = prepared.json()
        assert analysis["session"]["state"] == "awaiting_approval", analysis
        assert f'FROM "{table}"' in analysis["candidate"]["sql"]
        session = "query-sessions/" + analysis["session"]["session_id"]
        for action in ("approvals", "executions"):
            assert (
                await client.post(
                    f"{session}/{action}",
                    json={"workspace_id": "team"},
                    headers={"Idempotency-Key": uuid4().hex},
                )
            ).is_success
        result = await client.get(session + "/results", params={"workspace_id": "team"})
        assert result.json()["rows"] == [[4.25]]


@pytest.mark.anyio
async def test_manual_relationship_rejection_and_disjoint_keys(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        index = "workspaces/review/sources"
        headers = {"Content-Type": "text/csv", "X-Filename": "orders.csv"}
        uploaded = await client.post(
            index + "/csv", headers=headers, content=b"id,buyer\n1,7\n2,9\n3,7\n"
        )
        source_id = uploaded.json()["source"]["source_id"]
        base = f"{index}/{source_id}"
        headers["X-Filename"] = "accounts.csv"
        appended = await client.post(
            base + "/csv-files", headers=headers, content=b"id,account\n20,7\n21,9\n"
        )
        catalog = appended.json()
        assert catalog["relationship_proposals"] == []
        command = {
            "catalog_version": catalog["catalog"]["version"],
            "fields": ["orders", "buyer", "accounts", "account"],
        }
        assert (
            await client.post(base.replace("/review/", "/other/") + "/relationships", json=command)
        ).status_code == 404
        update = await client.post(base + "/relationships", json=command)
        assert update.is_success
        proposed = update.json()
        (mapping,) = proposed["relationship_proposals"]
        assert mapping["manual"] is True
        assert mapping["evidence"]["shared_distinct"] == 2
        assert proposed["catalog"]["relationship_ids"] == []
        binding = {"workspace_id": "review", "catalog_version": proposed["catalog"]["version"]}
        approved = await client.post(
            f"sources/{source_id}/catalog/review",
            json={**binding, "approved_relationship_ids": [mapping["proposal_id"]]},
        )
        assert approved.json()["catalog"]["relationship_ids"] == [mapping["proposal_id"]]
        rejected = await client.post(
            base + "/relationships",
            json={"catalog_version": binding["catalog_version"], "reject": mapping["proposal_id"]},
        )
        assert rejected.is_success
        assert rejected.json()["catalog"]["relationship_ids"] == []
        assert rejected.json()["relationship_proposals"] == []
        assert rejected.json()["source"]["status"] == "reviewing"
        assert (await client.post(base + "/relationships", json=command)).status_code == 409


@pytest.mark.anyio
async def test_opt_in_model_query_uses_schema_only_and_needs_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from text_to_sql_api.adapters.http_models import HttpModelProvider
    from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage

    tasks: list[ModelTask] = []

    async def complete(provider: HttpModelProvider, task: ModelTask) -> ModelResponse:
        tasks.append(task)
        if task.task_name == "result_interpretation":
            return ModelResponse('{"column":0,"observation":"range"}', ModelUsage(4, 3))
        return ModelResponse(
            content='{"decision":"query","sql":"SELECT COUNT(*) AS n FROM records"}',
            usage=ModelUsage(0, 0),
        )

    monkeypatch.setattr(HttpModelProvider, "complete", complete)
    app = create_app(
        Settings(
            environment="test", csv_upload_root=tmp_path, ai_provider="ollama", ai_model="test"
        )
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        upload = await client.post(
            "workspaces/team/sources/csv",
            content=b"label\nprivate-cell\n",
            headers={"Content-Type": "text/csv", "X-Filename": "records.csv"},
        )
        source = upload.json()
        source_id = source["source"]["source_id"]
        binding = {"workspace_id": "team", "catalog_version": source["catalog"]["version"]}
        assert (await client.post(f"sources/{source_id}/catalog/review", json=binding)).is_success
        command = {
            "workspace_id": "team",
            "source_id": source_id,
            "question": "How many records are present?",
        }
        local = await client.post(
            "query-sessions", json=command, headers={"Idempotency-Key": uuid4().hex}
        )
        assert local.json()["session"]["state"] == "abstained"
        assert not tasks
        prepared = await client.post(
            "query-sessions",
            json={**command, "use_model": True},
            headers={"Idempotency-Key": uuid4().hex},
        )
        assert prepared.json()["session"]["state"] == "awaiting_approval", prepared.text
        assert prepared.json()["result"] is None
        assert len(tasks) == 1
        assert "private-cell" not in repr(tasks[0])
        assert "label" in tasks[0].evidence.references[0].excerpt
        session = "query-sessions/" + prepared.json()["session"]["session_id"]
        args = {"workspace_id": "team", "revision": 1}
        assert (await client.post(session + "/interpretation", json=args)).status_code == 409
        for action in ("approvals", "executions"):
            completed = await client.post(
                session + "/" + action,
                json={"workspace_id": "team"},
                headers={"Idempotency-Key": uuid4().hex},
            )
            assert completed.is_success
        observation = await client.post(session + "/interpretation", json=args)
        assert observation.json()["observation"] == "n ranged from 1 to 1 across the returned rows."
        assert "private-cell" not in repr(tasks[-1])
        status_response = await client.get("settings/ai-providers")
        assert status_response.json()[0]["input_tokens"] == 4
        assert status_response.json()[0]["output_tokens"] == 3


@pytest.mark.anyio
async def test_sales_fixture_grounded_regional_totals(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as c,
    ):
        uploaded = await c.post(
            "workspaces/sales/sources/csv",
            content=await asyncio.to_thread((FIXTURES / "single/sales.csv").read_bytes),
            headers={"Content-Type": "text/csv", "X-Filename": "sales.csv"},
        )
        snapshot = uploaded.json()
        source_id = snapshot["source"]["source_id"]
        workspace = {"workspace_id": "sales"}
        assert (
            await c.post(
                f"sources/{source_id}/catalog/review",
                json={**workspace, "catalog_version": snapshot["catalog"]["version"]},
            )
        ).is_success

        async def post(path: str, data: dict[str, str]) -> httpx.Response:
            return await c.post(path, json=data, headers={"Idempotency-Key": uuid4().hex})

        question = await post(
            "query-sessions",
            {**workspace, "source_id": source_id, "question": "Total revenue by region"},
        )
        session = "query-sessions/" + question.json()["session"]["session_id"]
        assert question.json()["session"]["state"] == "awaiting_approval"
        for action in ("approvals", "executions"):
            assert (await post(session + "/" + action, workspace)).is_success
        rows = (await c.get(session + "/results", params=workspace)).json()["rows"]
        expected = json.loads(await asyncio.to_thread((FIXTURES / "expected.json").read_text))
        assert dict(rows) == expected["single"]


@pytest.mark.anyio
async def test_difficult_fixtures_expose_ambiguity_and_missing_values(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as c,
    ):
        index = "workspaces/difficult/sources"

        async def upload(path: str, filename: str) -> dict[str, Any]:
            response = await c.post(
                path,
                content=await asyncio.to_thread((FIXTURES / "difficult" / filename).read_bytes),
                headers={"Content-Type": "text/csv", "X-Filename": filename},
            )
            assert response.is_success
            return cast(dict[str, Any], response.json())

        first = await upload(index + "/csv", "ambiguous_orders.csv")
        source_id = first["source"]["source_id"]
        base = f"{index}/{source_id}"
        await upload(base + "/csv-files", "customers.csv")
        snapshot = await upload(base + "/csv-files", "unrelated.csv")
        links = snapshot["relationship_proposals"]
        assert {link["left_field"] for link in links} == {
            "customer_id",
            "billing_customer_id",
            "shipping_customer_id",
        }
        pairs = {(link["left_relation"], link["right_relation"]) for link in links}
        assert pairs == {("ambiguous_orders", "customers")}
        assert not snapshot["catalog"]["relationship_ids"]
        workspace = {"workspace_id": "difficult"}
        version = snapshot["catalog"]["version"]
        approved = await c.post(
            f"sources/{source_id}/catalog/review",
            json={
                **workspace,
                "catalog_version": version,
                "approved_relationship_ids": [link["proposal_id"] for link in links],
            },
        )
        assert approved.is_success
        tid = next(f["table_id"] for f in snapshot["files"] if f["relation_name"] == "customers")
        profile = await c.get(
            f"{base}/tables/{tid}/profile", params={"version": version, "field": "reported_sales"}
        )
        assert profile.json() == {"rows_examined": 3, "null_count": 1, "distinct_non_null": 2}
        query = await c.post(
            "query-sessions",
            json={**workspace, "source_id": source_id, "question": "Count order_id by region"},
            headers={"Idempotency-Key": uuid4().hex},
        )
        assert query.json()["session"]["state"] == "needs_clarification"
        assert query.json()["candidate"] is None
