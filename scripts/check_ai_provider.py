"""Opt-in live model check against the configured user's own provider."""
import argparse
import asyncio

from text_to_sql_api.adapters.http_models import ProviderError
from text_to_sql_api.api.routes.ai_providers import ConnectionProbe, LocalProviders
from text_to_sql_api.application.contracts import ModelTask
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import EvidenceBundle


async def run() -> None:
    registry = LocalProviders(Settings())
    try:
        result = await registry.complete(
            ModelTask(
                "live_probe",
                "Return connected true.",
                EvidenceBundle("live-probe", "local", ()),
                "One boolean named connected.",
                ConnectionProbe,
            )
        )
        if not ConnectionProbe.model_validate_json(result.content).connected:
            raise ProviderError("The configured model failed the structured response check.")
    except ProviderError as error:
        raise SystemExit(str(error)) from None
    print(f"Structured response received. Token usage: {result.usage}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept-provider-cost", action="store_true")
    args = parser.parse_args()
    if not args.accept_provider_cost:
        parser.error("Pass --accept-provider-cost to authorize one live provider probe.")
    asyncio.run(run())
