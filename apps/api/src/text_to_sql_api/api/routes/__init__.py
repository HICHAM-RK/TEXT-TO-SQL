"""Version-one HTTP routes."""

from fastapi import APIRouter

from text_to_sql_api.api.routes.health import router as health_router

router = APIRouter()
router.include_router(health_router)
