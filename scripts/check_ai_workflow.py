"""Run a live provider through the real CSV, SQL validation and approval API."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

import httpx
from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings

FIXTURES = Path(__file__).resolve().parents[1] / "apps/api/tests/fixtures/csv_mvp"


def checked(response: httpx.Response) -> Any:
    if not response.is_success:
        raise RuntimeError(
            f"{response.request.url.path} returned HTTP {response.status_code}"
        )
    return response.json()


async def analyze(
    client: httpx.AsyncClient,
    files: list[Path],
    question: str,
    expected: dict[str, float],
    workspace: str,
) -> None:
    sources = f"workspaces/{workspace}/sources"

    async def upload(file: Path, endpoint: str) -> dict[str, Any]:
        response = await client.post(
            endpoint,
            content=await asyncio.to_thread(file.read_bytes),
            headers={"Content-Type": "text/csv", "X-Filename": file.name},
        )
        return dict(checked(response))

    source = await upload(files[0], sources + "/csv")
    source_id = source["source"]["source_id"]
    scoped = f"{sources}/{source_id}"
    target = f"sources/{source_id}"
    if len(files) > 1:
        source = checked(
            await client.post(
                f"{scoped}/tables/{source['files'][0]['table_id']}/rename",
                json={
                    "name": "customers",
                    "catalog_version": source["catalog"]["version"],
                },
            )
        )
        for file in files[1:]:
            source = await upload(file, f"{scoped}/csv-files")
    binding = {
        "workspace_id": workspace,
        "catalog_version": source["catalog"]["version"],
    }
    checked(
        await client.post(
            f"{target}/catalog/review",
            json={
                **binding,
                "approved_relationship_ids": [
                    p["proposal_id"] for p in source["relationship_proposals"]
                ],
            },
        )
    )

    async def command(path: str, body: dict[str, Any]) -> dict[str, Any]:
        return dict(
            checked(
                await client.post(
                    path, json=body, headers={"Idempotency-Key": uuid4().hex}
                )
            )
        )

    async def verify_approved_result(query: dict[str, Any]) -> list[tuple[str, float]]:
        if (
            query["session"]["state"] != "awaiting_approval"
            or query.get("result_summary") is not None
            or query["validation"]["disposition"] != "passed"
        ):
            raise RuntimeError(
                "The workflow did not enforce validation before approval."
            )
        path = f"query-sessions/{query['session']['session_id']}"
        await command(path + "/approvals", {"workspace_id": workspace})
        execution = await command(path + "/executions", {"workspace_id": workspace})
        if execution["session"]["state"] != "succeeded":
            raise RuntimeError("The approved query did not execute successfully.")
        page = checked(
            await client.get(path + "/results", params={"workspace_id": workspace})
        )
        expected_rows = sorted(expected.items())
        actual_rows = sorted(
            (str(group), float(value)) for group, value in page["rows"]
        )
        if (
            page["total_row_count"] != len(expected_rows)
            or actual_rows != expected_rows
        ):
            raise RuntimeError(
                f"Returned totals {actual_rows} did not match {expected_rows}."
            )
        return actual_rows

    started = await command(
        "query-sessions",
        {
            "workspace_id": workspace,
            "source_id": source_id,
            "question": question,
            "use_model": True,
        },
    )
    state = started["session"]["state"]
    session = f"query-sessions/{started['session']['session_id']}"
    if state != "awaiting_approval":
        events = await client.get(
            session + "/events", params={"workspace_id": workspace, "follow": "false"}
        )
        messages = [
            json.loads(line.removeprefix("data: "))["display_message"]
            for line in events.text.splitlines()
            if line.startswith("data: ")
        ]
        detail = f" {messages[-1]}" if messages else ""
        raise RuntimeError(f"Model analysis stopped in state {state}.{detail}")
    actual_rows = await verify_approved_result(started)
    print(f"{len(files)} CSV(s), approved SQL, exact fixture totals: {actual_rows}")
    if len(files) == 1:
        interpretation = await command(
            session + "/interpretation",
            {
                "workspace_id": workspace,
                "revision": started["session"]["candidate_revision"],
            },
        )
        if not interpretation.get("observation"):
            raise RuntimeError("The provider returned no valid result interpretation.")
        print("Grounded result interpretation:", interpretation["observation"])

        assistant = await command(
            target + "/studio/assist",
            {
                **binding,
                "action": "explain",
                "sql": started["candidate"]["sql"],
                "prompt": "Explain what this approved query groups and sums.",
                "use_model": True,
            },
        )
        if not assistant.get("explanation"):
            raise RuntimeError("SQL Studio returned no explanation.")
        print("SQL Studio returned a structured explanation.")
        correction = await command(
            target + "/studio/assist",
            {
                **binding,
                "action": "fix",
                "sql": "SELEC region, SUM(revenue) FROM uploaded_data GROUP BY region",
                "prompt": "Correct the SELECT spelling and retain the same calculation.",
                "use_model": True,
            },
        )
        studio = await command(
            target + "/studio/validate", {**binding, "sql": correction["sql"]}
        )
        await verify_approved_result(studio["query"])
        print(
            "SQL Studio correction returned the exact fixture totals after separate approval."
        )


async def run_cases(client: httpx.AsyncClient, case: str, workspace: str) -> None:
    expected = json.loads((FIXTURES / "expected.json").read_text())
    if case in {"all", "single"}:
        await analyze(
            client,
            [FIXTURES / "single/sales.csv"],
            "What revenue does each region account for? Return each region and its summed revenue.",
            expected["single"],
            workspace,
        )
    if case in {"all", "related"}:
        await analyze(
            client,
            [
                FIXTURES / "related" / name
                for name in (
                    "customers.csv",
                    "orders.csv",
                    "products.csv",
                    "order_items.csv",
                )
            ],
            (
                "For each customers.region, sum products.unit_price multiplied by "
                "order_items.quantity. Use the approved joins through orders and "
                "include only regions with matching order lines."
            ),
            expected["related"],
            workspace,
        )


async def active_profile(client: httpx.AsyncClient) -> dict[str, Any]:
    profiles = checked(await client.get("settings/ai-providers"))
    active = next((profile for profile in profiles if profile["default"]), None)
    if active is None:
        raise RuntimeError("The local API has no default AI provider.")
    return active


async def run_saved_profile(
    client: httpx.AsyncClient, case: str, provider: str, model: str
) -> None:
    before = await active_profile(client)
    if (before["provider"], before["model"]) != (provider, model):
        raise RuntimeError(
            "The default provider and model do not match --local-profile."
        )
    workspace = f"provider-acceptance-{uuid4().hex}"
    try:
        await run_cases(client, case, workspace)
    finally:
        sources = checked(await client.get(f"workspaces/{workspace}/sources"))
        for source in sources:
            source_id = source["source"]["source_id"]
            checked(
                await client.post(
                    f"sources/{source_id}/deletion", json={"workspace_id": workspace}
                )
            )
    after = await active_profile(client)
    if (after["provider"], after["model"]) != (provider, model):
        raise RuntimeError("The default provider changed during the acceptance run.")
    print(
        f"{provider} / {model}: {after['input_tokens'] - before['input_tokens']} input, "
        f"{after['output_tokens'] - before['output_tokens']} output tokens added to the profile"
    )


async def main(case: str, local_profile: tuple[str, str] | None = None) -> None:
    if local_profile is not None:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8000/api/v1/",
            timeout=40,
            trust_env=False,
        ) as client:
            await run_saved_profile(client, case, *local_profile)
        return
    settings = Settings()
    if not settings.ai_provider or not settings.ai_model:
        raise RuntimeError("Set TEXT_TO_SQL_AI_PROVIDER and TEXT_TO_SQL_AI_MODEL.")
    if settings.ai_provider != "ollama" and not settings.ai_api_key:
        raise RuntimeError(
            "Set TEXT_TO_SQL_AI_API_KEY for the selected cloud provider."
        )
    with TemporaryDirectory(prefix="queryproof-acceptance-") as directory:
        app = create_app(
            settings.model_copy(
                update={
                    "environment": "test",
                    "csv_upload_root": Path(directory),
                    "app_database_dsn": None,
                }
            )
        )
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
            ) as client,
        ):
            await run_cases(client, case, "provider-acceptance")
            active = await active_profile(client)
            print(
                f"{active['provider']} / {active['model']}: "
                f"{active['input_tokens']} input, {active['output_tokens']} output tokens"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept-provider-cost", action="store_true")
    parser.add_argument("--case", choices=["all", "single", "related"], default="all")
    parser.add_argument("--local-profile", nargs=2, metavar=("PROVIDER", "MODEL"))
    args = parser.parse_args()
    if not args.accept_provider_cost:
        parser.error(
            "Pass --accept-provider-cost to authorize live requests to the configured provider."
        )
    try:
        profile = tuple(args.local_profile) if args.local_profile else None
        asyncio.run(main(args.case, profile))
    except (RuntimeError, httpx.RequestError) as error:
        raise SystemExit(str(error)) from None
