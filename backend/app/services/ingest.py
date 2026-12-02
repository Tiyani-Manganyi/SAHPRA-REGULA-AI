"""Ingestion pipeline: raw bytes -> extract -> chunk -> embed -> index.

Used by both the document-upload endpoint and the R2 ZIP ingestion endpoint.
This is the "training"/indexing step that teaches the agent your source
material: every supported document in R2 (or uploaded) is turned into
retrievable, embedded knowledge.
"""
from __future__ import annotations

import io
import logging
import os
import zipfile
from dataclasses import dataclass
from typing import List

from ..config import get_settings
from . import embeddings, extraction, score_parser
from .chunking import chunk_segments
from .vector_store import get_store

logger = logging.getLogger(__name__)


@dataclass
class IngestResult:
    document_id: str
    file_name: str
    chunks: int
    status: str


def ingest_document(file_name: str, raw: bytes, source_key: str) -> IngestResult:
    """Index a single supported document. Raises ValueError for bad input."""
    s = get_settings()
    ext = extraction.extension_of(file_name)
    if ext not in s.supported_extensions:
        raise ValueError(f"Unsupported file type '{ext or '(none)'}'.")

    max_bytes = s.max_upload_mb * 1024 * 1024
    if len(raw) > max_bytes:
        raise ValueError(f"File exceeds the {s.max_upload_mb} MB limit.")

    store = get_store()
    content_type = extraction.content_type_of(file_name)
    doc_id = store.add_document(file_name, source_key, content_type)
    try:
        segments = extraction.extract_segments(file_name, raw)
        chunks = chunk_segments(segments, s.chunk_size, s.chunk_overlap)
        if not chunks:
            store.finalize_document(doc_id, 0, "EMPTY")
            return IngestResult(doc_id, file_name, 0, "EMPTY")

        rows = [(c.page_or_section, c.text) for c in chunks]
        vectors = embeddings.embed_texts([c.text for c in chunks])
        count = store.add_chunks(doc_id, file_name, source_key, rows, vectors)
        store.finalize_document(doc_id, count, "INDEXED")

        try:
            full_text = "\n".join(seg_text for _label, seg_text in segments)
            findings = score_parser.parse_score_document(full_text, file_name)
            if findings:
                store.add_findings(doc_id, file_name, findings)
                logger.info(
                    "Extracted %s structured finding(s) from '%s'",
                    len(findings), file_name,
                )
        except Exception:
            logger.exception(
                "Structured findings extraction failed for '%s' (non-fatal)",
                file_name,
            )

        logger.info("Indexed '%s' (%s chunks)", file_name, count)
        return IngestResult(doc_id, file_name, count, "INDEXED")
    except Exception as exc:
        logger.exception("Ingestion failed for '%s'", file_name)
        store.finalize_document(doc_id, 0, "FAILED")
        raise


@dataclass
class ZipIngestResult:
    processed: int
    skipped: int
    chunks: int


def _is_safe_entry(name: str) -> bool:
    """Reject directory traversal / absolute paths inside the archive."""
    if not name or name.endswith("/"):
        return False
    norm = os.path.normpath(name)
    if norm.startswith("..") or os.path.isabs(norm) or ".." in norm.split(os.sep):
        return False
    return True


def ingest_zip_bytes(zip_bytes: bytes, source_prefix: str) -> ZipIngestResult:
    """Ingest every supported entry inside an in-memory ZIP archive.

    The archive is read entirely in memory. Entries are never written to a
    user-controlled filesystem path; traversal and size limits are enforced.
    """
    s = get_settings()
    processed = skipped = total_chunks = 0
    entry_cap = s.zip_max_entry_mb * 1024 * 1024
    total_cap = s.zip_max_total_mb * 1024 * 1024
    seen_uncompressed = 0

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > s.zip_max_entries:
            raise ValueError(
                f"Archive has {len(infos)} entries; limit is {s.zip_max_entries}."
            )
        for info in infos:
            name = info.filename
            if not _is_safe_entry(name):
                logger.warning("Skipping unsafe ZIP entry: %r", name)
                skipped += 1
                continue
            if extraction.extension_of(name) not in s.supported_extensions:
                skipped += 1
                continue
            if info.file_size > entry_cap:
                logger.warning("Skipping oversized ZIP entry: %s (%s bytes)",
                               name, info.file_size)
                skipped += 1
                continue
            seen_uncompressed += info.file_size
            if seen_uncompressed > total_cap:
                raise ValueError("Archive uncompressed size exceeds the limit.")

            raw = zf.read(info)
            source_key = f"{source_prefix}::{name}"
            try:
                result = ingest_document(os.path.basename(name), raw, source_key)
                if result.chunks > 0:
                    processed += 1
                    total_chunks += result.chunks
                else:
                    skipped += 1
            except Exception:
                skipped += 1  # already logged inside ingest_document

    return ZipIngestResult(processed=processed, skipped=skipped, chunks=total_chunks)


@dataclass
class BucketIngestResult:
    total_objects: int
    processed: int
    skipped: int
    chunks: int
    failed: List[str]


def ingest_entire_bucket() -> BucketIngestResult:
    """Walk every object in the configured R2 bucket and index everything
    supported: plain documents are ingested directly, .zip archives are
    extracted and ingested entry-by-entry. This is the "train on all R2
    products" sync used by the dashboard / R2 storage page.
    """
    from . import r2_client

    s = get_settings()
    objects = r2_client.list_objects()
    processed = skipped = total_chunks = 0
    failed: List[str] = []

    for obj in objects:
        key = obj.key
        ext = extraction.extension_of(key)
        source_key_check = f"r2::{key}"
        try:
            if key.lower().endswith(".zip"):
                # For ZIPs, check if we've ingested anything with this prefix already
                # (can't cheaply check per-entry without reading the whole ZIP)
                zip_bytes = r2_client.get_object_bytes(key)
                result = ingest_zip_bytes(zip_bytes, source_prefix=key)
                processed += result.processed
                skipped += result.skipped
                total_chunks += result.chunks
            elif ext in s.supported_extensions:
                # Skip if already indexed with same source key
                if get_store().is_already_indexed(source_key_check):
                    logger.info("Skipping already-indexed object: %s", key)
                    skipped += 1
                    continue
                raw = r2_client.get_object_bytes(key)
                doc_result = ingest_document(
                    os.path.basename(key), raw, source_key=source_key_check
                )
                if doc_result.chunks > 0:
                    processed += 1
                    total_chunks += doc_result.chunks
                else:
                    skipped += 1
            else:
                skipped += 1
        except Exception as exc:
            logger.exception("Bucket sync failed for object '%s'", key)
            failed.append(key)
            skipped += 1

    return BucketIngestResult(
        total_objects=len(objects),
        processed=processed,
        skipped=skipped,
        chunks=total_chunks,
        failed=failed,
    )


def ingest_r2_object(key: str) -> IngestResult:
    """Ingest a single non-ZIP supported document directly from R2 by key."""
    from . import r2_client

    raw = r2_client.get_object_bytes(key)
    return ingest_document(os.path.basename(key), raw, source_key=f"r2::{key}")


def seed_knowledge_base_if_empty() -> int:
    """On first run, auto-index every document in data/seed_documents/ so the
    agent ships with a real, working knowledge base instead of an empty one.

    Returns the number of documents newly indexed (0 if the store already had
    content, or no seed folder/files were found).
    """
    s = get_settings()
    store = get_store()
    docs, _ = store.counts()
    if docs > 0:
        return 0

    # data_dir is typically "./data"; seed_documents sits alongside it, e.g.
    # backend/data (vector store) and backend/data/seed_documents (sources).
    # On Vercel, DATA_DIR=/tmp/data but the bundled seed files are in the
    # repository at backend/data/seed_documents, so check both locations.
    data_root = os.path.abspath(s.data_dir)
    seed_dir = os.path.normpath(os.path.join(data_root, "seed_documents"))

    if not os.path.isdir(seed_dir):
        # Fallback: look relative to this file's package root (backend/app/services/)
        # → go up 3 levels to reach the backend/ dir, then data/seed_documents
        _pkg_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        seed_dir = os.path.join(_pkg_root, "data", "seed_documents")

    if not os.path.isdir(seed_dir):
        return 0

    indexed = 0
    for name in sorted(os.listdir(seed_dir)):
        path = os.path.join(seed_dir, name)
        if not os.path.isfile(path):
            continue
        ext = extraction.extension_of(name)
        if ext not in s.supported_extensions:
            continue
        try:
            with open(path, "rb") as f:
                raw = f.read()
            result = ingest_document(name, raw, source_key=f"seed::{name}")
            if result.chunks > 0:
                indexed += 1
                logger.info("Seeded knowledge base with '%s' (%s chunks)",
                            name, result.chunks)
        except Exception:
            logger.exception("Failed to seed document '%s'", name)

    return indexed
