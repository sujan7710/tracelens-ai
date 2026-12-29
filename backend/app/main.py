from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.services.seed import seed_demo_data_if_empty

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    init_db()
    if settings.auto_seed_demo_data:
        db = SessionLocal()
        try:
            result = seed_demo_data_if_empty(db)
            if result["seeded_files"] or result["seeded_docs"]:
                logger.info(
                    "Seeded demo data: %s log files, %s knowledge docs",
                    result["seeded_files"],
                    result["seeded_docs"],
                )
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="TraceLens AI API",
        description="Intelligent application log analysis and automated root cause investigation platform.",
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.get("/", tags=["root"])
    def root():
        return {
            "name": settings.app_name,
            "tagline": "Understand incidents. Find root causes. Resolve faster.",
            "version": __version__,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
