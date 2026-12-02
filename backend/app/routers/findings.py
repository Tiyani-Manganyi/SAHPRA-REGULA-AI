"""Structured CTD/SCoRE compliance findings, derived automatically from
indexed source documents (see services.score_parser)."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends

from ..auth import User, get_current_user
from ..schemas import FindingItem, FindingsResponse
from ..services.vector_store import get_store

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("", response_model=FindingsResponse)
@router.get("/", response_model=FindingsResponse, include_in_schema=False)
def list_findings(_: User = Depends(get_current_user)) -> FindingsResponse:
    rows = get_store().get_all_findings()
    items: List[FindingItem] = [
        FindingItem(
            finding_ref=r["finding_ref"],
            file_name=r["file_name"],
            section=r["section"],
            title=r["title"],
            substance=r["substance"],
            status=r["status"],
            priority=r["priority"],
            summary=r["summary"],
        )
        for r in rows
    ]
    return FindingsResponse(count=len(items), data=items)
