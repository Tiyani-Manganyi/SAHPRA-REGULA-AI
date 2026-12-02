"""Chat, search, and knowledge-base endpoints for the regulatory agent."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import User, get_current_user
from ..schemas import ChatRequest, ChatResponse, KBStatsResponse, SearchRequest, SearchResponse
from ..services.agent import answer_question, get_knowledge_base_stats, search_documents

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, _: User = Depends(get_current_user)) -> ChatResponse:
    if not req.message or not req.message.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Message must not be empty.")
    try:
        return answer_question(req.message, history=req.history)
    except Exception as exc:  # pragma: no cover
        logger.exception("Chat failed")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "The agent could not complete your request. Check that the model "
            "provider and vector store are configured.",
        ) from exc


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest, _: User = Depends(get_current_user)) -> SearchResponse:
    """Direct document search — returns ranked source chunks without generating an answer.
    Useful for exploring what regulatory documents say about a topic."""
    if not req.query or not req.query.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Query must not be empty.")
    try:
        top_k = max(1, min(req.top_k, 50))  # Clamp between 1 and 50
        results = search_documents(req.query.strip(), top_k=top_k)
        return SearchResponse(query=req.query, results=results, count=len(results))
    except Exception as exc:
        logger.exception("Search failed")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Search failed.") from exc


@router.get("/kb-stats", response_model=KBStatsResponse)
def kb_stats(_: User = Depends(get_current_user)) -> KBStatsResponse:
    """Return knowledge base statistics — document count, chunk count, coverage."""
    try:
        stats = get_knowledge_base_stats()
        return KBStatsResponse(**stats)
    except Exception as exc:
        logger.exception("KB stats failed")
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not retrieve KB stats.") from exc
