"""Cloudflare R2 endpoints: list source objects and ingest documents/archives
into the RAG knowledge base ("training" the agent on your R2 bucket)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from ..auth import User, get_current_user
from ..config import get_settings
from ..schemas import (
    IngestAllResponse,
    IngestObjectResponse,
    IngestZipResponse,
    R2ListResponse,
)
from ..services import extraction, r2_client
from ..services.ingest import ingest_entire_bucket, ingest_r2_object, ingest_zip_bytes

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/r2", tags=["r2"])


@router.get("/objects", response_model=R2ListResponse)
def list_r2_objects(_: User = Depends(get_current_user)) -> R2ListResponse:
    # Return empty list when R2 is not configured — no crash, just no objects
    if not r2_client.is_configured():
        return R2ListResponse(count=0, data=[])
    try:
        objects = r2_client.list_objects()
    except r2_client.R2Error as exc:
        logger.warning("R2 list failed: %s", exc)
        return R2ListResponse(count=0, data=[])
    return R2ListResponse(count=len(objects), data=objects)


@router.post("/ingest-zip", response_model=IngestZipResponse)
def ingest_zip(
    key: str = Query(..., description="R2 object key of the .zip archive"),
    _: User = Depends(get_current_user),
) -> IngestZipResponse:
    if not key.lower().endswith(".zip"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Only .zip object keys can be ingested.")
    try:
        zip_bytes = r2_client.get_object_bytes(key)
    except r2_client.R2Error as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc

    try:
        result = ingest_zip_bytes(zip_bytes, source_prefix=key)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        logger.exception("ZIP ingestion failed for key=%s", key)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "ZIP ingestion failed. See server logs.") from exc

    return IngestZipResponse(
        key=key,
        processed=result.processed,
        skipped=result.skipped,
        chunks=result.chunks,
    )


@router.post("/ingest-object", response_model=IngestObjectResponse)
def ingest_object(
    key: str = Query(..., description="R2 object key of a single supported document"),
    _: User = Depends(get_current_user),
) -> IngestObjectResponse:
    """Index one non-ZIP document (PDF, DOCX, TXT, MD, CSV, JSON, XML)
    directly from R2, without needing to wrap it in an archive first."""
    s = get_settings()
    ext = extraction.extension_of(key)
    if ext not in s.supported_extensions:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Unsupported file type '{ext or '(none)'}'. Supported: "
            f"{', '.join(sorted(s.supported_extensions))}",
        )
    try:
        result = ingest_r2_object(key)
    except r2_client.R2Error as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        logger.exception("Object ingestion failed for key=%s", key)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "Ingestion failed. See server logs.") from exc

    return IngestObjectResponse(
        key=key,
        file_name=result.file_name,
        chunks=result.chunks,
        status=result.status,
    )


@router.post("/ingest-all", response_model=IngestAllResponse)
def ingest_all(_: User = Depends(get_current_user)) -> IngestAllResponse:
    """Sync and index every supported object in the configured R2 bucket —
    this is the "train the model on all R2 products" action used by the
    Dashboard and R2 Storage pages."""
    try:
        result = ingest_entire_bucket()
    except r2_client.R2Error as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        logger.exception("Full bucket sync failed")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "Bucket sync failed. See server logs.") from exc

    return IngestAllResponse(
        total_objects=result.total_objects,
        processed=result.processed,
        skipped=result.skipped,
        chunks=result.chunks,
        failed=result.failed,
    )


class ClearReingestResponse(BaseModel):
    cleared_docs: int
    cleared_chunks: int
    total_objects: int
    processed: int
    skipped: int
    chunks: int
    failed: list


@router.post("/clear-and-reingest", response_model=ClearReingestResponse)
def clear_and_reingest(_: User = Depends(get_current_user)) -> ClearReingestResponse:
    """Clear the entire knowledge base and re-index everything from R2.
    Use this when you've uploaded new documents and want a fresh index."""
    from ..services.vector_store import get_store

    store = get_store()
    docs_before, chunks_before = store.counts()

    # Clear the store
    try:
        store.clear()
        logger.info("Cleared knowledge base: %s docs, %s chunks removed", docs_before, chunks_before)
    except Exception as exc:
        logger.exception("Failed to clear knowledge base")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            f"Could not clear knowledge base: {exc}") from exc

    # Re-ingest from R2
    try:
        result = ingest_entire_bucket()
    except r2_client.R2Error as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    except Exception as exc:
        logger.exception("Re-ingest after clear failed")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "Re-ingest failed. See server logs.") from exc

    return ClearReingestResponse(
        cleared_docs=docs_before,
        cleared_chunks=chunks_before,
        total_objects=result.total_objects,
        processed=result.processed,
        skipped=result.skipped,
        chunks=result.chunks,
        failed=result.failed,
    )
