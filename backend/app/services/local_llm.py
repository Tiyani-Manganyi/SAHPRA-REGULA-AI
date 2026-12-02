"""Local AI answer-generation engine — no external API required.

This module replaces the Gemini text-generation client with a fully local,
self-contained answer engine.  It uses TF-IDF keyword extraction, sentence
scoring, and template-based composition to produce well-structured,
source-grounded answers from RAG-retrieved document chunks.

The engine is specifically tuned for SAHPRA regulatory intelligence work:
it understands regulatory terminology, produces citation-rich answers, and
gracefully handles cases where the source material is insufficient.
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from typing import Dict, List, Optional, Tuple

from . import glossary

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Text-processing utilities
# ---------------------------------------------------------------------------

_SENT_RE = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')
_WORD_RE = re.compile(r'[a-z0-9]+')

# Common English stop words (compact set for efficiency)
_STOP_WORDS = frozenset(
    "a an the and or but in on at to for of is it that this was were be been "
    "being have has had do does did will would shall should may might can could "
    "are am not no nor so if then than when where which who whom what how all "
    "each every both few more most other some such only own same too very just "
    "also already still even now here there these those their them they he she "
    "his her its our your by with from into through during before after above "
    "below between under over again further once about up out off down".split()
)


def _tokenize(text: str) -> List[str]:
    """Lowercase word tokens, excluding stop words.

    Regulatory synonyms are normalised to a shared canonical term first (see
    services.glossary), so "active ingredient" and "API" score identically
    against each other when matching a question to source sentences.
    """
    normalized = glossary.normalize_text(text)
    return [w for w in _WORD_RE.findall(normalized) if w not in _STOP_WORDS and len(w) > 1]


def _sentences(text: str) -> List[str]:
    """Split text into sentences (simple rule-based)."""
    sents = _SENT_RE.split(text.strip())
    result = []
    for s in sents:
        s = s.strip()
        if len(s) > 15:  # Skip very short fragments
            result.append(s)
    return result if result else [text.strip()]


def _tf_idf_keywords(text: str, top_n: int = 15) -> List[str]:
    """Extract top-N keywords by term frequency (IDF approximation built in)."""
    tokens = _tokenize(text)
    if not tokens:
        return []
    freq = Counter(tokens)
    total = len(tokens)
    scored = []
    for word, count in freq.items():
        tf = count / total
        # Approximate IDF boost for shorter/rarer words
        idf_approx = math.log(1 + 10 / (1 + count))
        scored.append((word, tf * idf_approx))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [w for w, _ in scored[:top_n]]


# ---------------------------------------------------------------------------
# Sentence scoring against a question
# ---------------------------------------------------------------------------

def _score_sentence(sentence: str, question_tokens: set, question_keywords: List[str]) -> float:
    """Score a sentence by relevance to the question."""
    sent_tokens = set(_tokenize(sentence))
    if not sent_tokens:
        return 0.0

    # Overlap with question tokens
    overlap = len(sent_tokens & question_tokens)
    overlap_score = overlap / max(len(question_tokens), 1)

    # Keyword bonus
    keyword_set = set(question_keywords)
    kw_overlap = len(sent_tokens & keyword_set)
    kw_score = kw_overlap / max(len(keyword_set), 1)

    # Prefer longer, more informative sentences (but not too long)
    length = len(sentence.split())
    length_score = min(length / 25, 1.0) if length > 5 else 0.3

    # Bonus for sentences with regulatory/factual indicators
    indicator_bonus = 0.0
    indicators = ["must", "shall", "require", "guideline", "regulation",
                   "section", "act", "schedule", "amendment", "notice",
                   "directive", "condition", "approval", "licence", "license",
                   "permit", "comply", "compliance", "standard", "procedure",
                   "sahpra", "medicine", "medical", "device", "product",
                   "applicant", "holder", "registration"]
    sent_lower = sentence.lower()
    for ind in indicators:
        if ind in sent_lower:
            indicator_bonus += 0.05
    indicator_bonus = min(indicator_bonus, 0.3)

    return (overlap_score * 0.4) + (kw_score * 0.3) + (length_score * 0.1) + (indicator_bonus * 0.2)


# ---------------------------------------------------------------------------
# Answer composition engine
# ---------------------------------------------------------------------------

class LocalLLM:
    """A local, self-contained answer engine using extractive + compositional NLP."""

    def __init__(self) -> None:
        self._model_name = "SAHPRA-RAG-Engine-v1.0"

    @property
    def available(self) -> bool:
        return True

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_output_tokens: int = 2048,
    ) -> Optional[str]:
        """Generate a grounded answer from RAG source excerpts.

        Parses the structured prompt built by agent.py, extracts the question
        and source blocks, scores sentences, and composes a coherent answer.
        """
        try:
            question, sources = self._parse_prompt(user_prompt)
            if not sources:
                return None

            answer = self._compose_answer(question, sources)
            return answer if answer else None

        except Exception as exc:
            logger.error("Local LLM generation failed: %s", exc)
            return None

    def _parse_prompt(self, prompt: str) -> Tuple[str, List[Dict]]:
        """Parse the structured prompt from agent._build_prompt()."""
        question = ""
        sources = []

        # Extract question
        q_match = re.search(r'Question:\n(.+?)(?:\n\nSource excerpts:)', prompt, re.DOTALL)
        if q_match:
            question = q_match.group(1).strip()

        # Extract source blocks
        source_pattern = re.compile(
            r'\[Source (\d+)\] File: (.+?) \| Location: (.+?)\n(.+?)(?=\[Source \d+\]|Using only the excerpts)',
            re.DOTALL
        )
        for m in source_pattern.finditer(prompt):
            sources.append({
                "index": int(m.group(1)),
                "file": m.group(2).strip(),
                "location": m.group(3).strip(),
                "text": m.group(4).strip(),
            })

        return question, sources

    def _compose_answer(self, question: str, sources: List[Dict]) -> str:
        """Compose a well-structured answer from scored source sentences."""
        q_tokens = set(_tokenize(question))
        q_keywords = _tf_idf_keywords(question)

        # Score all sentences from all sources
        scored_sentences: List[Tuple[float, str, str, str]] = []  # (score, text, file, location)

        for src in sources:
            sents = _sentences(src["text"])
            for sent in sents:
                score = _score_sentence(sent, q_tokens, q_keywords)
                scored_sentences.append((score, sent, src["file"], src["location"]))

        # Sort by relevance score
        scored_sentences.sort(key=lambda x: x[0], reverse=True)

        if not scored_sentences:
            return "The available source material does not contain sufficient information to answer this question."

        # Determine question type for answer structure
        q_lower = question.lower()
        is_definition = any(w in q_lower for w in ["what is", "what are", "define", "meaning of", "definition"])
        is_process = any(w in q_lower for w in ["how to", "how do", "process", "procedure", "steps", "how does"])
        is_list = any(w in q_lower for w in ["list", "what are the", "types of", "categories", "requirements"])
        is_comparison = any(w in q_lower for w in ["difference", "compare", "versus", "vs", "distinguish"])
        is_yesno = any(w in q_lower for w in ["is it", "can i", "do i", "does", "should", "is there"])

        # Build the answer
        parts = []

        # Opening line based on question type
        if is_definition:
            parts.append(self._build_definition_answer(question, scored_sentences))
        elif is_process:
            parts.append(self._build_process_answer(question, scored_sentences))
        elif is_list:
            parts.append(self._build_list_answer(question, scored_sentences))
        elif is_yesno:
            parts.append(self._build_direct_answer(question, scored_sentences))
        else:
            parts.append(self._build_general_answer(question, scored_sentences))

        answer = "\n\n".join(p for p in parts if p)

        # Ensure answer isn't too short
        if len(answer) < 50 and scored_sentences:
            top = scored_sentences[0]
            answer = f"{top[1]} ({top[2]}, {top[3]})"

        return answer

    def _build_definition_answer(self, question: str, scored: List[Tuple]) -> str:
        """Build an answer for definitional questions."""
        lines = []
        used = set()
        top_sents = [s for s in scored if s[0] > 0.1][:6]

        if top_sents:
            # Lead with the highest-scored sentence
            first = top_sents[0]
            lines.append(f"Based on the available regulatory documentation: {first[1]} ({first[2]}, {first[3]})")
            used.add(first[1])

            # Add supporting details
            for sent in top_sents[1:]:
                if sent[1] not in used:
                    lines.append(f"{sent[1]} ({sent[2]}, {sent[3]})")
                    used.add(sent[1])

        return "\n\n".join(lines) if lines else ""

    def _build_process_answer(self, question: str, scored: List[Tuple]) -> str:
        """Build an answer for process/procedure questions."""
        lines = []
        used = set()
        top_sents = [s for s in scored if s[0] > 0.1][:8]

        if top_sents:
            lines.append("According to the source documentation, the relevant process involves the following:")
            lines.append("")
            for i, sent in enumerate(top_sents, 1):
                if sent[1] not in used:
                    lines.append(f"{i}. {sent[1]} ({sent[2]}, {sent[3]})")
                    used.add(sent[1])

        return "\n".join(lines) if lines else ""

    def _build_list_answer(self, question: str, scored: List[Tuple]) -> str:
        """Build an answer for list/enumeration questions."""
        lines = []
        used = set()
        top_sents = [s for s in scored if s[0] > 0.1][:8]

        if top_sents:
            lines.append("Based on the indexed regulatory documents, the following points are relevant:")
            lines.append("")
            for sent in top_sents:
                if sent[1] not in used:
                    lines.append(f"• {sent[1]} ({sent[2]}, {sent[3]})")
                    used.add(sent[1])

        return "\n".join(lines) if lines else ""

    def _build_direct_answer(self, question: str, scored: List[Tuple]) -> str:
        """Build an answer for yes/no or direct questions."""
        lines = []
        used = set()
        top_sents = [s for s in scored if s[0] > 0.1][:5]

        if top_sents:
            first = top_sents[0]
            lines.append(f"Based on the regulatory source material: {first[1]} ({first[2]}, {first[3]})")
            used.add(first[1])

            if len(top_sents) > 1:
                lines.append("")
                lines.append("Additional relevant context:")
                for sent in top_sents[1:]:
                    if sent[1] not in used:
                        lines.append(f"• {sent[1]} ({sent[2]}, {sent[3]})")
                        used.add(sent[1])

        return "\n".join(lines) if lines else ""

    def _build_general_answer(self, question: str, scored: List[Tuple]) -> str:
        """Build a general answer with structured citations."""
        lines = []
        used = set()
        top_sents = [s for s in scored if s[0] > 0.05][:7]

        if not top_sents:
            return "The available source excerpts do not contain sufficient information to fully answer this question. Please ensure the relevant regulatory documents have been ingested."

        # Group sentences by source file for coherence
        by_file: Dict[str, List[Tuple]] = {}
        for sent in top_sents:
            fname = sent[2]
            if fname not in by_file:
                by_file[fname] = []
            by_file[fname].append(sent)

        for fname, file_sents in by_file.items():
            for sent in file_sents:
                if sent[1] not in used:
                    lines.append(f"{sent[1]} ({sent[2]}, {sent[3]})")
                    used.add(sent[1])

        if lines:
            intro = "Based on the indexed regulatory documentation:\n"
            return intro + "\n\n".join(lines)

        return ""


# ---------------------------------------------------------------------------
# Singleton access (mirrors the old gemini.py API)
# ---------------------------------------------------------------------------

_client: Optional[LocalLLM] = None


def get_local_llm() -> LocalLLM:
    global _client
    if _client is None:
        _client = LocalLLM()
    return _client
