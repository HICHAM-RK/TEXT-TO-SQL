"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from text_to_sql_api.api.routes import router
from text_to_sql_api.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create an application with explicit, testable configuration."""

    current_settings = settings or Settings()
    application = FastAPI(
        title=current_settings.app_name,
        version=current_settings.app_version,
    )
    application.state.settings = current_settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=current_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key"],
    )
    application.include_router(router, prefix=current_settings.api_prefix)
    return application


app = create_app()
