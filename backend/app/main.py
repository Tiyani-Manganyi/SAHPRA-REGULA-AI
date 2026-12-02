"""FastAPI application entry point for the SAHPRA Regulatory Intelligence API.

Run locally:
    uvicorn app.main:app --reload --port 8000

The frontend talks to this service at {VITE_API_URL}, default
http://localhost:8000/api — all routes are mounted under the /api prefix.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .logging_conf import configure_logging
from .routers import chat, documents, findings, health, r2

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Retrieval-augmented regulatory agent backed by Cloudflare R2 "
                "source storage and a local AI engine.",
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount every router under /api so paths match the frontend service layer.
for module in (health, documents, chat, r2, findings):
    app.include_router(module.router, prefix=settings.api_prefix)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api_prefix": settings.api_prefix,
    }


import os as _os

if _os.environ.get("VERCEL") != "1":
    @app.on_event("startup")
    def on_startup() -> None:
        logger.info("Starting %s v%s (%s)", settings.app_name,
                    settings.app_version, settings.environment)
        from .services import embeddings
        from .services.ingest import seed_knowledge_base_if_empty
        from .services.vector_store import get_store

        provider = embeddings.provider()

        try:
            seeded = seed_knowledge_base_if_empty()
            if seeded:
                logger.info("Auto-seeded knowledge base with %s document(s)", seeded)
        except Exception:
            logger.exception("Knowledge base seeding failed (continuing without it)")

        docs, chunks = get_store().counts()
        logger.info("Embedding provider=%s | indexed documents=%s chunks=%s | "
                    "auth_required=%s", provider, docs, chunks, settings.require_auth)
