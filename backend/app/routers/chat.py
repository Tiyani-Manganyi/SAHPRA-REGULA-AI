"""Chat endpoint: ask the retrieval-augmented regulatory agent."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import User, get_current_user
from ..schemas import ChatRequest, ChatResponse
from ..services.agent import answer_question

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
