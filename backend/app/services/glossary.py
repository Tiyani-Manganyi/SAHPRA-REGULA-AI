"""SAHPRA / pharmaceutical-regulatory domain glossary.

A lightweight, hand-curated synonym map covering CTD/SAHPRA regulatory
terminology (API, FPP, dossier structure, quality/impurity language, common
abbreviations, etc.). Both the embedding engine and the local answer engine
normalise tokens through this map before scoring, so a question phrased with
one term ("active ingredient") retrieves and scores chunks written with a
synonymous term ("API", "active pharmaceutical ingredient") just as well.

This is what lets a small, fully local TF-IDF-style engine behave as if it
understands regulatory vocabulary, without needing an external LLM.
"""
from __future__ import annotations

import re
from typing import Dict, List

# canonical -> variant phrases/words that should normalise to it.
# Keys are the canonical single-token form used internally.
_GROUPS: Dict[str, List[str]] = {
    "api": [
        "api", "apis", "active pharmaceutical ingredient",
        "active pharmaceutical ingredients", "active ingredient",
        "active ingredients", "drug substance",
    ],
    "fpp": [
        "fpp", "finished pharmaceutical product", "finished product",
        "drug product", "final product",
    ],
    "ctd": [
        "ctd", "common technical document", "ectd",
        "electronic common technical document",
    ],
    "dossier": ["dossier", "application dossier", "submission", "filing"],
    "sahpra": [
        "sahpra", "south african health products regulatory authority",
        "regulatory authority", "the authority",
    ],
    "registration": [
        "registration", "licensing", "licence", "license", "marketing authorisation",
        "marketing authorization", "approval",
    ],
    "impurity": [
        "impurity", "impurities", "related substances", "degradation product",
        "degradation products", "degradant", "degradants",
    ],
    "nitrosamine": [
        "nitrosamine", "nitrosamines", "n-nitrosamine", "n-nitrosamines",
        "genotoxic impurity", "genotoxic impurities",
    ],
    "pharmacopoeia": [
        "pharmacopoeia", "pharmacopeia", "monograph", "usp", "ph eur",
        "british pharmacopoeia", "bp",
    ],
    "stability": [
        "stability", "stability data", "shelf life", "retest period",
        "storage condition", "storage conditions",
    ],
    "specification": [
        "specification", "specifications", "spec", "specs", "acceptance criteria",
    ],
    "manufacturer": [
        "manufacturer", "manufacturers", "manufacturing site", "manufacturing sites",
        "manufacturing facility",
    ],
    "gmp": [
        "gmp", "good manufacturing practice", "good manufacturing practices",
    ],
    "bcs": [
        "bcs", "biopharmaceutics classification system", "bcs class", "bcs classification",
    ],
    "psd": [
        "psd", "particle size distribution", "particle size",
    ],
    "assay": ["assay", "assays", "content assay", "potency"],
    "applicant": [
        "applicant", "applicants", "holder", "registration holder",
        "marketing authorisation holder", "mah",
    ],
    "deficiency": [
        "deficiency", "deficiencies", "finding", "findings", "query", "queries",
        "outstanding item", "outstanding items",
    ],
    "medicine": [
        "medicine", "medicines", "medicinal product", "medicinal products",
        "pharmaceutical product", "pharmaceutical products", "drug", "drugs",
    ],
    "module3": [
        "module 3", "quality module", "module3", "m3",
    ],
    "module1": ["module 1", "administrative module", "module1", "m1"],
    "module2": [
        "module 2", "quality overall summary", "qos", "module2", "m2",
        "non-clinical overview", "clinical overview",
    ],
    "module4": [
        "module 4", "non-clinical module", "module4", "m4",
        "non-clinical study report", "non-clinical study reports",
    ],
    "module5": [
        "module 5", "clinical module", "module5", "m5",
        "clinical study report", "clinical study reports",
    ],
    "bioequivalence": [
        "bioequivalence", "bioequivalence study", "bioequivalence studies",
        "be study", "be studies", "biowaiver", "biowaivers",
    ],
    "dissolution": [
        "dissolution", "dissolution profile", "dissolution profiles",
        "dissolution testing", "in vitro dissolution",
    ],
    "pharmacovigilance": [
        "pharmacovigilance", "pv", "safety monitoring", "post-marketing surveillance",
    ],
    "adverseevent": [
        "adverse event", "adverse events", "adverse drug reaction",
        "adverse drug reactions", "adr", "adrs", "side effect", "side effects",
    ],
    "gmpinspection": [
        "gmp inspection", "gmp inspections", "site inspection", "site inspections",
        "inspection report", "inspection reports",
    ],
    "startingmaterial": [
        "starting material", "starting materials", "raw material", "raw materials",
    ],
    "batch": [
        "batch", "batches", "lot", "lots", "batch number", "batch numbers",
        "lot number", "lot numbers",
    ],
    "validation": [
        "validation", "process validation", "method validation",
        "analytical method validation",
    ],
    "labelling": [
        "labelling", "labeling", "package insert", "patient information leaflet",
        "pil", "professional information", "package insert leaflet",
        "summary of product characteristics", "spc",
    ],
    "excipient": [
        "excipient", "excipients", "inactive ingredient", "inactive ingredients",
    ],
    "sampling": [
        "sampling", "sampling plan", "sample size",
    ],
    "riskassessment": [
        "risk assessment", "risk assessments", "risk evaluation",
        "risk management plan", "rmp",
    ],
    "shelflife": [
        "shelf life", "expiry date", "expiration date", "shelf-life",
    ],
    "containerclosure": [
        "container closure", "container closure system",
        "packaging material", "packaging materials", "primary packaging",
    ],
}

# Reverse lookup, longest phrase first so multi-word variants match before
# their single-word substrings do.
_PHRASE_TO_CANON: Dict[str, str] = {}
for canon, variants in _GROUPS.items():
    for v in variants:
        _PHRASE_TO_CANON[v] = canon

_SORTED_PHRASES = sorted(_PHRASE_TO_CANON.keys(), key=len, reverse=True)
_PHRASE_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(p) for p in _SORTED_PHRASES) + r")\b"
) if _SORTED_PHRASES else None


def normalize_text(text: str) -> str:
    """Replace known regulatory synonyms/phrases with their canonical form.

    Case-insensitive, word-boundary-safe. This runs *before* tokenization in
    both the embeddings and local-LLM scoring paths, so "active ingredient",
    "API" and "active pharmaceutical ingredient" all collapse onto the same
    token and therefore the same embedding buckets / keyword-overlap score.
    """
    if not _PHRASE_PATTERN or not text:
        return text
    lowered = text.lower()

    def _sub(m: "re.Match[str]") -> str:
        return _PHRASE_TO_CANON[m.group(1)]

    return _PHRASE_PATTERN.sub(_sub, lowered)


def canonical_terms() -> List[str]:
    return sorted(_GROUPS.keys())
