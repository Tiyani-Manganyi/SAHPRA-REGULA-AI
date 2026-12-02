"""Lexical (keyword) scoring, shared by the vector store's hybrid search and
the local answer engine.

The local embedding engine (services.embeddings) is a deterministic hashing
scheme: fast and dependency-free, but it has an inherent noise floor — two
unrelated chunks can share a non-trivial cosine similarity purely from hash
collisions. Blending in a direct lexical overlap score (computed on the real
token sets, not hashed) substantially improves precision without needing a
real neural embedding model. This is the basis of the hybrid retrieval used
by VectorStore.search().
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable, List, Set

from . import glossary

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP_WORDS = frozenset(
    "a an the and or but in on at to for of is it that this was were be been "
    "being have has had do does did will would shall should may might can could "
    "are am not no nor so if then than when where which who whom what how all "
    "each every both few more most other some such only own same too very just "
    "also already still even now here there these those their them they".split()
)


def tokenize(text: str) -> List[str]:
    """Glossary-normalised, stop-word-filtered token list."""
    normalized = glossary.normalize_text(text)
    return [w for w in _TOKEN.findall(normalized) if w not in _STOP_WORDS and len(w) > 1]


def token_set(text: str) -> Set[str]:
    return set(tokenize(text))


def overlap_score(query_tokens: Set[str], candidate_text: str) -> float:
    """Score how well a candidate chunk's vocabulary covers the query's.

    Returns a value in [0, 1]: the fraction of distinct query terms that
    actually appear in the candidate text, weighted slightly toward rarer
    (longer) query terms so generic words contribute less than specific
    regulatory terminology.
    """
    if not query_tokens:
        return 0.0
    cand_tokens = token_set(candidate_text)
    if not cand_tokens:
        return 0.0
    cand_counts = Counter(tokenize(candidate_text))

    matched_weight = 0.0
    total_weight = 0.0
    for t in query_tokens:
        weight = 1.0 + math.log(len(t)) * 0.3  # longer/specific terms count more
        total_weight += weight
        if t in cand_tokens:
            # small bonus for terms that recur often in the candidate chunk
            freq_bonus = min(cand_counts.get(t, 0), 3) * 0.05
            matched_weight += weight + freq_bonus

    if total_weight == 0:
        return 0.0
    return max(0.0, min(1.0, matched_weight / (total_weight * 1.15)))
