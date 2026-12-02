"""Text extraction from supported document formats.

Each extractor returns a list of (page_or_section_label, text) segments so the
agent can cite a page number or section when answering.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import os
import xml.etree.ElementTree as ET
from typing import List, Tuple

logger = logging.getLogger(__name__)

Segment = Tuple[str, str]  # (page_or_section, text)


def extension_of(file_name: str) -> str:
    return os.path.splitext(file_name)[1].lower()


def content_type_of(file_name: str) -> str:
    return extension_of(file_name).lstrip(".") or "bin"


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_pdf(raw: bytes) -> List[Segment]:
    from pypdf import PdfReader

    segments: List[Segment] = []
    reader = PdfReader(io.BytesIO(raw))
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("PDF page %s extraction failed: %s", i, exc)
            text = ""
        if text.strip():
            segments.append((f"Page {i}", text))
    return segments


def _extract_docx(raw: bytes) -> List[Segment]:
    from docx import Document

    doc = Document(io.BytesIO(raw))
    parts: List[str] = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    text = "\n".join(parts)
    return [("Document", text)] if text.strip() else []


def _extract_csv(raw: bytes) -> List[Segment]:
    text = _decode(raw)
    rows = list(csv.reader(io.StringIO(text)))
    lines = [", ".join(r) for r in rows if any(c.strip() for c in r)]
    body = "\n".join(lines)
    return [("Table", body)] if body.strip() else []


def _extract_json(raw: bytes) -> List[Segment]:
    text = _decode(raw)
    try:
        obj = json.loads(text)
        pretty = json.dumps(obj, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        pretty = text
    return [("JSON", pretty)] if pretty.strip() else []


def _extract_xml(raw: bytes) -> List[Segment]:
    text = _decode(raw)
    try:
        root = ET.fromstring(text)
        collected: List[str] = []

        def walk(node: ET.Element) -> None:
            if node.text and node.text.strip():
                collected.append(f"{node.tag}: {node.text.strip()}")
            for attr, val in node.attrib.items():
                collected.append(f"{node.tag}@{attr}: {val}")
            for child in node:
                walk(child)

        walk(root)
        body = "\n".join(collected)
    except ET.ParseError:
        body = text
    return [("XML", body)] if body.strip() else []


def _extract_plain(raw: bytes) -> List[Segment]:
    text = _decode(raw)
    return [("Document", text)] if text.strip() else []


_EXTRACTORS = {
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
    ".csv": _extract_csv,
    ".json": _extract_json,
    ".xml": _extract_xml,
    ".txt": _extract_plain,
    ".md": _extract_plain,
}


def extract_segments(file_name: str, raw: bytes) -> List[Segment]:
    """Extract (label, text) segments for a supported file. Returns [] if empty."""
    ext = extension_of(file_name)
    extractor = _EXTRACTORS.get(ext)
    if extractor is None:
        raise ValueError(f"Unsupported file type: {ext or '(none)'}")
    return extractor(raw)
