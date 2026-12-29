from __future__ import annotations

from fastapi import APIRouter

from app.api.analytics import router as analytics_router
from app.api.health import router as health_router
from app.api.incidents import router as incidents_router
from app.api.knowledge import router as knowledge_router
from app.api.llm import router as llm_router
from app.api.logs import router as logs_router

api_router = APIRouter(prefix="/api")
api_router.include_router(health_router)
api_router.include_router(llm_router)
api_router.include_router(logs_router)
api_router.include_router(analytics_router)
api_router.include_router(incidents_router)
api_router.include_router(knowledge_router)
