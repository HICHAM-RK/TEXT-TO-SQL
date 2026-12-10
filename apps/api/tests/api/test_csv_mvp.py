"""CSV collection lifecycle and analytical values from independent synthetic fixtures."""

import asyncio
import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings

FIXTURES = Path(__file__).parents[1] / "fixtures" / "csv_mvp"


@pytest.mark.anyio
async def test_four_table_import_review_revision_and_known_join(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
        ) as client,
    ):
        collections = "workspaces/data-team/sources"

        async def send(url: str, path: Path) -> httpx.Response:
            return await client.post(
                url,
                content=await asyncio.to_thread(path.read_bytes),
                headers={"Content-Type": "text/csv", "X-Filename": path.name},
            )

        customers = (await send(collections + "/csv", FIXTURES / "related/customers.csv")).json()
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
            SELECT entry_id, amount FROM uploaded_data WHERE entry_id >= 49996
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
