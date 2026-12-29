from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
    logger.info(
        "Starting %s v%s (env=%s, ephemeral_storage=%s, protect_destructive=%s, groq_configured=%s)",
        settings.app_name,
        __version__,
        settings.app_env,
        settings.ephemeral_storage,
        settings.demo_protect_destructive,
        settings.groq_key_configured,
    )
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

    origins = settings.cors_origins_list
    allow_creds = "*" not in origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=allow_creds,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Demo-Admin-Token"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.error("Unhandled server error (%s)", exc.__class__.__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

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
