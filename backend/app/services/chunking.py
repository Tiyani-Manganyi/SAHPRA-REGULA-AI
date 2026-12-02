"""Split extracted segments into overlapping, embeddable text chunks."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

Segment = Tuple[str, str]  # (page_or_section, text)

_WHITESPACE = re.compile(r"[ \t\r\f\v]+")
_BLANKLINES = re.compile(r"\n{3,}")


@dataclass
class Chunk:
    page_or_section: str
    text: str


def _normalise(text: str) -> str:
    text = _WHITESPACE.sub(" ", text)
    text = _BLANKLINES.sub("\n\n", text)
    return text.strip()


def _split_segment(text: str, size: int, overlap: int) -> List[str]:
    """Greedy sentence/paragraph-aware splitter with character overlap."""
    text = _normalise(text)
    if not text:
        return []
    if len(text) <= size:
        return [text]

    # Prefer to break on paragraph, then sentence, then whitespace boundaries.
    pieces: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            window = text[start:end]
            for sep in ("\n\n", ". ", "\n", " "):
                idx = window.rfind(sep)
                if idx > size * 0.5:  # only break if reasonably far in
                    end = start + idx + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            pieces.append(chunk)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return pieces


def chunk_segments(segments: List[Segment], size: int, overlap: int) -> List[Chunk]:
    chunks: List[Chunk] = []
    for label, text in segments:
        for piece in _split_segment(text, size, overlap):
            chunks.append(Chunk(page_or_section=label, text=piece))
    return chunks
