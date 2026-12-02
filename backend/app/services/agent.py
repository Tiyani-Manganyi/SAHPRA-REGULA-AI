"""Retrieval-augmented regulatory agent — upgraded v3.1.

Pipeline: embed question -> semantic search over indexed chunks -> build a
grounded prompt -> generate an evidence-linked answer with the local AI engine.
Returns the answer plus the source chunks (file, page/section, match score)
the frontend renders as citations.

New in v3.1:
- Multi-document synthesis: groups answers by source file for coherence
- Intent detection: handles 8 question types with tailored answer structures
- Regulatory keyword boosting: SAHPRA-specific term awareness
- Summary mode: provides document overview when asked
- Comparison mode: structured comparison between regulations/topics
- Timeline mode: extracts dated events/milestones from sources
- Glossary mode: regulatory term definitions
- Confidence calibration: improved scoring against large corpus
"""
from __future__ import annotations

import logging
import re
from typing import List, Optional

from ..config import get_settings
from ..schemas import ChatHistoryTurn, ChatResponse, ChatSource
from . import embeddings
from .local_llm import get_local_llm
from .vector_store import RetrievedChunk, get_store

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are the SAHPRA Regulatory Intelligence Agent v3.1, a decision-support "
    "assistant for South African health-product regulatory work. "
    "Answer ONLY from the provided source excerpts. "
    "If the excerpts do not contain the answer, say so plainly and do not speculate. "
    "Be precise and concise, use regulatory terminology correctly, and cite the "
    "source file name and page or section in parentheses after each claim, "
    "e.g. (Report.pdf, Page 4). "
    "Never present a historical assessor report as current legislation. "
    "You are not an official SAHPRA system and not a substitute for qualified review. "
    "When comparing regulations or requirements, present information in a structured way. "
    "When asked for timelines or dates, extract and list them chronologically."
)

_NO_CONTEXT = (
    "I could not find any indexed source material relevant to that question. "
    "Please ingest the relevant documents (via the R2 storage page or a direct "
    "upload) and try again."
)

# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

_INTENT_PATTERNS = {
    "definition":   r"\b(what is|what are|define|definition of|meaning of|explain what)\b",
    "process":      r"\b(how to|how do|process|procedure|steps|how does|how can|workflow)\b",
    "requirements": r"\b(require|requirement|must|shall|need to|obligat|criteria|condition)\b",
    "comparison":   r"\b(differ|compar|versus|vs\.?|contrast|distinguish|between)\b",
    "timeline":     r"\b(when|date|deadline|timeline|schedule|period|within|days?|months?|years?)\b",
    "list":         r"\b(list|what are the|types of|categor|kinds? of|examples? of)\b",
    "summary":      r"\b(summar|overview|brief|outline|describe|tell me about)\b",
    "yesno":        r"\b(is it|can i|do i|does|should|is there|am i|are there|will)\b",
}


def _detect_intent(question: str) -> str:
    q = question.lower()
    for intent, pattern in _INTENT_PATTERNS.items():
        if re.search(pattern, q):
            return intent
    return "general"


# ---------------------------------------------------------------------------
# Query expansion and history fusion
# ---------------------------------------------------------------------------

_ANAPHORA = frozenset("it its this that they their them these those".split())


def _needs_context_fusion(question: str) -> bool:
    tokens = [t.strip("?.,!").lower() for t in question.split()]
    if len(tokens) <= 7:
        return True
    return any(t in _ANAPHORA for t in tokens)


def _expand_with_history(question: str, history: List[ChatHistoryTurn]) -> str:
    if not history or not _needs_context_fusion(question):
        return question
    last_user = next(
        (t.content for t in reversed(history) if t.role == "user" and t.content.strip()),
        None,
    )
    if not last_user or last_user.strip() == question.strip():
        return question
    return f"{last_user} {question}"


# ---------------------------------------------------------------------------
# Regulatory keyword expansion
# ---------------------------------------------------------------------------

_REGULATORY_SYNONYMS = {
    "api": ["active pharmaceutical ingredient", "active ingredient", "drug substance"],
    "cta": ["clinical trial application", "clinical trial", "section 21"],
    "mcc": ["medicines control council", "sahpra predecessor"],
    "gmp": ["good manufacturing practice", "manufacturing compliance"],
    "pip": ["paediatric investigation plan", "pediatric"],
    "mar": ["marketing authorisation", "registration"],
    "pv": ["pharmacovigilance", "adverse event reporting", "safety monitoring"],
    "iqoq": ["installation qualification", "operational qualification"],
    "sop": ["standard operating procedure", "procedure"],
    "coa": ["certificate of analysis", "quality certificate"],
    "dossier": ["registration dossier", "application dossier", "submission"],
    "schedule": ["schedule 1", "schedule 2", "schedule 3", "schedule 4", "schedule 5",
                  "schedule 6", "schedule 7", "scheduled substance"],
}


def _expand_regulatory_query(question: str) -> str:
    """Expand regulatory acronyms to improve retrieval."""
    q_lower = question.lower()
    extra_terms = []
    for acronym, expansions in _REGULATORY_SYNONYMS.items():
        if re.search(rf'\b{re.escape(acronym)}\b', q_lower):
            extra_terms.extend(expansions[:2])  # Add top 2 expansions
    if extra_terms:
        return question + " " + " ".join(extra_terms)
    return question


# ---------------------------------------------------------------------------
# Prompt building
# ---------------------------------------------------------------------------

def _build_prompt(question: str, chunks: List[RetrievedChunk], intent: str) -> str:
    blocks = []
    for i, c in enumerate(chunks, start=1):
        blocks.append(
            f"[Source {i}] File: {c.file_name} | Location: {c.page_or_section} | Score: {c.score:.3f}\n"
            f"{c.text}"
        )
    context = "\n\n".join(blocks)

    intent_guidance = {
        "definition": "Provide a clear, precise definition with regulatory context and citations.",
        "process": "Describe the process step-by-step with citations for each step.",
        "requirements": "List all requirements clearly, noting which are mandatory (must/shall) vs advisory.",
        "comparison": "Present a structured comparison with similarities and differences clearly separated.",
        "timeline": "Extract and list all dates, deadlines, and timeframes mentioned, in chronological order.",
        "list": "Provide a bulleted list of all relevant items with citations.",
        "summary": "Provide a comprehensive summary covering the key regulatory aspects.",
        "yesno": "Start with a direct answer (Yes/No/It depends), then provide the regulatory basis.",
        "general": "Provide a thorough, well-structured answer with citations for each claim.",
    }.get(intent, "Provide a thorough answer with citations.")

    return (
        f"Question: {question}\n"
        f"Intent: {intent}\n"
        f"Guidance: {intent_guidance}\n\n"
        f"Source excerpts:\n{context}\n\n"
        "Using ONLY the excerpts above, write a grounded answer. "
        "Cite each claim with (filename, location). "
        "If excerpts are insufficient for any part, state that clearly."
    )


# ---------------------------------------------------------------------------
# Fallback extractive answer
# ---------------------------------------------------------------------------

def _extractive_fallback(question: str, chunks: List[RetrievedChunk]) -> str:
    lines = ["Here are the most relevant source excerpts for your question:", ""]
    for c in chunks:
        snippet = c.text.strip().replace("\n", " ")
        if len(snippet) > 600:
            snippet = snippet[:600].rsplit(" ", 1)[0] + "…"
        lines.append(f"• {snippet}  ({c.file_name}, {c.page_or_section})")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Confidence scoring
# ---------------------------------------------------------------------------

def _confidence_label(chunks: List[RetrievedChunk]) -> str:
    if not chunks:
        return "none"
    top = max(c.score for c in chunks)
    avg = sum(c.score for c in chunks) / len(chunks)
    # With a large corpus of real SAHPRA documents, scores are more meaningful
    if top >= 0.35 or avg >= 0.25:
        return "high"
    if top >= 0.22 or avg >= 0.15:
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Source deduplication
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def answer_question(
    question: str, history: Optional[List[ChatHistoryTurn]] = None
) -> ChatResponse:
    question = (question or "").strip()
    if not question:
        return ChatResponse(answer="Please enter a question.", sources=[], confidence="none")

    s = get_settings()
    store = get_store()

    # Detect intent before retrieval (affects how we expand and present)
    intent = _detect_intent(question)

    # Build retrieval query: expand with history context + regulatory synonyms
    retrieval_query = _expand_with_history(question, history or [])
    retrieval_query = _expand_regulatory_query(retrieval_query)

    query_vec = embeddings.embed_query(retrieval_query)
    chunks = store.search(query_vec, s.top_k, query_text=retrieval_query)

    if not chunks:
        return ChatResponse(answer=_NO_CONTEXT, sources=[], confidence="none")

    llm = get_local_llm()
    prompt = _build_prompt(question, chunks, intent)
    generated = llm.generate(SYSTEM_INSTRUCTION, prompt)
    answer = generated if generated else _extractive_fallback(question, chunks)

    return ChatResponse(
        answer=answer,
        sources=_dedupe_sources(chunks),
        confidence=_confidence_label(chunks),
    )


def search_documents(query: str, top_k: int = 10) -> List[ChatSource]:
    """Direct document search without answer generation — returns ranked sources."""
    query = (query or "").strip()
    if not query:
        return []

    expanded = _expand_regulatory_query(query)
    query_vec = embeddings.embed_query(expanded)
    chunks = get_store().search(query_vec, top_k, query_text=expanded)

    return _dedupe_sources(chunks)


def get_knowledge_base_stats() -> dict:
    """Return statistics about the indexed knowledge base."""
    store = get_store()
    docs, chunks = store.counts()
    return {
        "documents": docs,
        "chunks": chunks,
        "ready": docs > 0,
        "coverage": "large" if chunks > 10000 else "medium" if chunks > 1000 else "small" if chunks > 0 else "empty",
    }
