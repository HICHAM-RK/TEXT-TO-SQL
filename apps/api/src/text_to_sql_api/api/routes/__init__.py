"""Version-one HTTP routes."""

from fastapi import APIRouter

from text_to_sql_api.api.routes.ai_providers import router as ai_providers_router
from text_to_sql_api.api.routes.csv_sources import router as csv_sources_router
from text_to_sql_api.api.routes.feedback import router as feedback_router
from text_to_sql_api.api.routes.health import router as health_router
from text_to_sql_api.api.routes.history import router as history_router
from text_to_sql_api.api.routes.insights import router as insights_router
from text_to_sql_api.api.routes.reviewed_queries import router as reviewed_queries_router
from text_to_sql_api.api.routes.settings import router as settings_router
from text_to_sql_api.api.routes.studio import router as studio_router

router = APIRouter()
router.include_router(health_router)
router.include_router(csv_sources_router)
router.include_router(reviewed_queries_router)
router.include_router(feedback_router)
router.include_router(studio_router)
router.include_router(history_router)
router.include_router(insights_router)
router.include_router(settings_router)
router.include_router(ai_providers_router)
