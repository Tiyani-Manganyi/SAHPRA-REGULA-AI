"""Structured finding extraction for SAHPRA SCoRE-style CTD assessment reports.

A SCoRE (Summary of Critical Regulatory Elements) report is organised as a
sequence of CTD-numbered section headings (e.g. "3.2.S.3.2 Impurities
(Amlodipine Besylate,)") each followed by the assessor's review text for that
section, for every active pharmaceutical ingredient (API) in the product.

This module turns that structure into machine-readable findings: one record
per CTD section, per API, with a derived review status and priority. It is
what lets the Compliance Review page show *real*, document-derived findings
instead of a hand-typed sample table — the agent reads the same structure a
human reviewer would and produces the same kind of action-item list,
automatically, for whatever SCoRE-style report is indexed.

This is a deterministic, auditable heuristic parser (regex + keyword rules)
— not a guess from a generative model — so every finding can be traced back
to the exact section heading and sentence that produced it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

_HEADING_RE = re.compile(
    r"^(?P<section>\d\.\d\.[A-Z]{1,3}(?:\.\d+){0,2})\s+"
    r"(?P<title>[A-Za-z][A-Za-z /&-]*?)"
    r"\s*\((?P<substance>[^)]*)\)\s*$"
)

# Phrases that signal the assessor flagged an outstanding deficiency /
# requested applicant action, drawn from real SAHPRA SCoRE review language.
_DEFICIENCY_PHRASES = [
    "required to", "you are required", "revise the", "must be",
    "should be submitted", "not acceptable", "not been discussed",
    "not been provided", "not discussed", "not provided", "deficien",
    "outstanding", "is required", "needs to be", "commitment to",
]

# Phrases/marks signalling the assessor found the section acceptable.
_ACCEPTABLE_WORDS = ("acceptable", "approved", "in line with")
_ACCEPTABLE_MARKS = ("√", "Ö")

_HIGH_PRIORITY_SIGNALS = [
    "nitrosamine", "carcinogen", "genotoxic", "critical", "safety",
]


@dataclass
class ScoreFinding:
    id: str
    section: str
    title: str
    substance: str
    status: str  # "outstanding" | "acceptable" | "reviewed"
    priority: str  # "high" | "medium" | "low"
    summary: str


def _classify(body: str) -> Tuple[str, str]:
    """Return (status, priority) for a section's assessor remarks."""
    lower = body.lower()
    has_deficiency = any(p in lower for p in _DEFICIENCY_PHRASES)
    has_acceptable = (
        any(mark in body for mark in _ACCEPTABLE_MARKS)
        or any(w in lower for w in _ACCEPTABLE_WORDS)
    )

    if has_deficiency:
        status = "outstanding"
        priority = "high" if any(s in lower for s in _HIGH_PRIORITY_SIGNALS) else "medium"
    elif has_acceptable:
        status = "acceptable"
        priority = "low"
    else:
        status = "reviewed"
        priority = "low"
    return status, priority


def _summary(body: str, limit: int = 220) -> str:
    text = " ".join(body.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _finding_prefix(substance_raw: str) -> str:
    first_word = re.split(r"[ ,]+", substance_raw)[0] if substance_raw else "GEN"
    prefix = re.sub(r"[^A-Za-z]", "", first_word)[:3].upper()
    return prefix or "GEN"


def parse_score_document(full_text: str, file_name: str) -> List[ScoreFinding]:
    """Parse a document's full extracted text into structured CTD findings.

    Returns an empty list for documents that don't look like a SCoRE/CTD
    report (no recognisable section headings) — this makes it safe to run
    unconditionally over every ingested document.
    """
    lines = [ln.strip() for ln in full_text.split("\n")]
    heading_idx = [i for i, ln in enumerate(lines) if _HEADING_RE.match(ln)]
    if not heading_idx:
        return []

    findings: List[ScoreFinding] = []
    counters: Dict[str, int] = {}

    for pos, start in enumerate(heading_idx):
        end = heading_idx[pos + 1] if pos + 1 < len(heading_idx) else len(lines)
        m = _HEADING_RE.match(lines[start])
        if not m:
            continue
        section = m.group("section").strip()
        title = m.group("title").strip()
        substance_raw = m.group("substance").strip(" ,.")
        substance = substance_raw or "Unspecified API"

        body_lines = [lines[j] for j in range(start + 1, end) if lines[j]]
        body = "\n".join(body_lines)
        if not body:
            continue  # heading with no assessor text yet (e.g. a sub-heading)

        status, priority = _classify(body)
        if status == "reviewed" and len(body) < 40:
            # Too little content to be a meaningful finding (e.g. a bare
            # cross-reference line) — skip rather than manufacture noise.
            continue

        prefix = _finding_prefix(substance_raw)
        counters[prefix] = counters.get(prefix, 0) + 1
        finding_id = f"{prefix}-{counters[prefix]:02d}"

        findings.append(
            ScoreFinding(
                id=finding_id,
                section=section,
                title=title,
                substance=substance,
                status=status,
                priority=priority,
                summary=_summary(body),
            )
        )

    return findings
