"""Retrieval-augmented regulatory agent.

Pipeline: embed question -> semantic search over indexed chunks -> build a
grounded prompt -> generate an evidence-linked answer with the local AI engine.
Returns the answer plus the source chunks (file, page/section, match score)
the frontend renders as citations.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from ..config import get_settings
from ..schemas import ChatHistoryTurn, ChatResponse, ChatSource
from . import embeddings
from .local_llm import get_local_llm
from .vector_store import RetrievedChunk, get_store

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are the SAHPRA Regulatory Intelligence Agent, a decision-support "
    "assistant for South African health-product regulatory work. Answer ONLY "
    "from the provided source excerpts. If the excerpts do not contain the "
    "answer, say so plainly and do not speculate. Be precise and concise, use "
    "regulatory terminology correctly, and cite the source file name and page "
    "or section in parentheses after each claim, e.g. (Report.pdf, Page 4). "
    "Never present a historical assessor report as current legislation. You are "
    "not an official SAHPRA system and not a substitute for qualified review."
)

_NO_CONTEXT = (
    "I could not find any indexed source material relevant to that question. "
    "Please ingest the relevant documents (via the R2 storage page or a direct "
    "upload) and try again."
)


def _build_prompt(question: str, chunks: List[RetrievedChunk]) -> str:
    blocks = []
    for i, c in enumerate(chunks, start=1):
        blocks.append(
            f"[Source {i}] File: {c.file_name} | Location: {c.page_or_section}\n"
            f"{c.text}"
        )
    context = "\n\n".join(blocks)
    return (
        f"Question:\n{question}\n\n"
        f"Source excerpts:\n{context}\n\n"
        "Using only the excerpts above, write a grounded answer with inline "
        "citations (file name and page/section). If the excerpts are "
        "insufficient, state that clearly."
    )


def _extractive_fallback(question: str, chunks: List[RetrievedChunk]) -> str:
    """Compose a readable answer from excerpts when generation is unavailable."""
    lines = [
        "Here are the most relevant source excerpts for your question:",
        "",
    ]
    for c in chunks:
        snippet = c.text.strip().replace("\n", " ")
        if len(snippet) > 500:
            snippet = snippet[:500].rsplit(" ", 1)[0] + "…"
        lines.append(f"• {snippet}  ({c.file_name}, {c.page_or_section})")
    return "\n".join(lines)


def _confidence_label(chunks: List[RetrievedChunk]) -> str:
    """Derive a simple high/medium/low confidence label from the top retrieval
    score, so the frontend can flag answers that are only weakly grounded in
    the indexed source material instead of presenting every answer the same."""
    if not chunks:
        return "none"
    top = max(c.score for c in chunks)
    # Calibrated against the local TF-IDF-hash embedding's real cosine-
    # similarity range for this corpus: genuinely on-topic regulatory
    # questions score ~0.25-0.35+, while off-topic/unrelated questions
    # settle around ~0.15-0.17 — there is no inflated "0.5 floor" here
    # since vector_store.search now returns raw clamped cosine similarity.
    if top >= 0.30:
        return "high"
    if top >= 0.20:
        return "medium"
    return "low"


_ANAPHORA = frozenset("it its this that they their them these those".split())


def _needs_context_fusion(question: str) -> bool:
    """Heuristic for "this is probably a follow-up" — short questions or ones
    using a pronoun instead of naming a subject ("what about its stability?")
    need the previous turn's subject folded in before retrieval, otherwise
    they retrieve almost nothing useful on their own."""
    tokens = [t.strip("?.,!").lower() for t in question.split()]
    if len(tokens) <= 7:
        return True
    return any(t in _ANAPHORA for t in tokens)


def _expand_with_history(question: str, history: List[ChatHistoryTurn]) -> str:
    """Fold the previous user turn into the retrieval query for follow-up
    questions, so conversation context (not just the single latest message)
    drives what gets retrieved. The original `question` is still what's shown
    back to the user and used in the answer prompt — only retrieval uses the
    expanded form."""
    if not history or not _needs_context_fusion(question):
        return question
    last_user = next(
        (t.content for t in reversed(history) if t.role == "user" and t.content.strip()),
        None,
    )
    if not last_user or last_user.strip() == question.strip():
        return question
    return f"{last_user} {question}"


def _dedupe_sources(chunks: List[RetrievedChunk]) -> List[ChatSource]:
    best: dict[tuple, ChatSource] = {}
    for c in chunks:
        key = (c.file_name, c.source_key, c.page_or_section)
        existing = best.get(key)
        if existing is None or c.score > existing.score:
            best[key] = ChatSource(
                file_name=c.file_name,
                source_key=c.source_key,
                page_or_section=c.page_or_section,
                score=round(c.score, 4),
            )
    return sorted(best.values(), key=lambda s: s.score, reverse=True)


def answer_question(
    question: str, history: Optional[List[ChatHistoryTurn]] = None
) -> ChatResponse:
    question = (question or "").strip()
    if not question:
        return ChatResponse(answer="Please enter a question.", sources=[], confidence="none")

    s = get_settings()
    store = get_store()
    retrieval_query = _expand_with_history(question, history or [])
    query_vec = embeddings.embed_query(retrieval_query)
    chunks = store.search(query_vec, s.top_k, query_text=retrieval_query)

    if not chunks:
        return ChatResponse(answer=_NO_CONTEXT, sources=[], confidence="none")

    llm = get_local_llm()
    prompt = _build_prompt(question, chunks)
    generated = llm.generate(SYSTEM_INSTRUCTION, prompt)
    answer = generated if generated else _extractive_fallback(question, chunks)

    return ChatResponse(
        answer=answer,
        sources=_dedupe_sources(chunks),
        confidence=_confidence_label(chunks),
    )
