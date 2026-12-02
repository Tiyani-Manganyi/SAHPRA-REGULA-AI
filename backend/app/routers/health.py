"""Health / status endpoint."""
from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings
from ..schemas import HealthResponse
from ..services import embeddings
from ..services.local_llm import get_local_llm
from ..services.r2_client import is_configured as r2_configured
from ..services.vector_store import get_store

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    docs, chunks = get_store().counts()
    llm = get_local_llm()
    return HealthResponse(
        status="ok",
        service=s.app_name,
        version=s.app_version,
        environment=s.environment,
        documents=docs,
        chunks=chunks,
        embedding_provider=embeddings.provider(),
        gemini_model=llm.model_name if llm.available else "unavailable",
        r2_configured=r2_configured(),
    )
