"""Document library: list indexed documents and upload/index new ones."""
from __future__ import annotations

import logging
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from ..auth import User, get_current_user
from ..config import get_settings
from ..schemas import DocumentItem, UploadResponse
from ..services import extraction
from ..services.ingest import ingest_document
from ..services.vector_store import get_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=List[DocumentItem])
@router.get("/", response_model=List[DocumentItem], include_in_schema=False)
def list_documents(_: User = Depends(get_current_user)) -> List[DocumentItem]:
    return get_store().list_documents()


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    _: User = Depends(get_current_user),
) -> UploadResponse:
    s = get_settings()
    file_name = file.filename or "upload.bin"
    ext = extraction.extension_of(file_name)
    if ext not in s.supported_extensions:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '{ext or '(none)'}'. Allowed: "
                   f"{', '.join(sorted(s.supported_extensions))}.",
        )

    raw = await file.read()
    if not raw:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty.")

    try:
        result = ingest_document(file_name, raw, source_key=f"upload/{file_name}")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        logger.exception("Upload ingestion failed")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Upload or indexing failed. See server logs for details.",
        ) from exc

    return UploadResponse(
        id=result.document_id,
        file_name=result.file_name,
        chunks=result.chunks,
        status=result.status,
    )
