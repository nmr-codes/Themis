import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.db.session import get_db
from app.routers import admin, ai, auth, chat, consultations, engagement, reference, specialist_portal, specialists
from app.seed import init_db

log = logging.getLogger("themis")

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.validate_for_runtime()
    init_db(seed_demo_data=settings.seed_demo_data)
    if not settings.openai_enabled:
        log.info("OPENAI_API_KEY not set: AI triage uses the built-in rule engine")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Backend for Themis (Huquqiy Yordam): legal triage, specialist catalogue, consultations with escrow, chat, reviews and admin.",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    install_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    for module in (auth, reference, specialists, specialist_portal, consultations, chat, engagement, ai, admin):
        api.include_router(module.router)
    app.include_router(api)

    @app.get("/health", tags=["health"])
    def health(db: Session = Depends(get_db)):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "environment": settings.environment, "ai_engine": "openai" if settings.openai_enabled else "rules"}

    return app


app = create_app()
