"""Persistent vector store backed by SQLite + NumPy.

Document metadata and chunk vectors live in a single SQLite database on disk.
Cosine similarity search is performed in-process with NumPy, which is more than
adequate for the document volumes handled by this service and keeps deployment
dependency-free (no external vector database required).

If you later outgrow this, the interface (add_document / add_chunks / search)
maps cleanly onto Qdrant or pgvector.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import numpy as np

from ..config import get_settings
from ..schemas import DocumentItem
from . import lexical

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    document_id: str
    file_name: str
    source_key: str
    page_or_section: str
    text: str
    score: float


class VectorStore:
    def __init__(self, db_path: str, dim: int, provider: str):
        self._db_path = db_path
        self._dim = dim
        self._provider = provider
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self._init_db()
        self._enforce_provider()

    # ---- connection -------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    source_key TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'INDEXED',
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    source_key TEXT NOT NULL,
                    page_or_section TEXT NOT NULL,
                    text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);
                CREATE TABLE IF NOT EXISTS findings (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    finding_ref TEXT NOT NULL,
                    section TEXT NOT NULL,
                    title TEXT NOT NULL,
                    substance TEXT NOT NULL,
                    status TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_findings_doc ON findings(document_id);
                """
            )

    def _enforce_provider(self) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key='embedding'").fetchone()
            tag = f"{self._provider}:{self._dim}"
            if row is None:
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES('embedding', ?)", (tag,)
                )
            elif row["value"] != tag:
                logger.warning(
                    "Vector store was built with embedding '%s' but the active "
                    "provider is '%s'. Existing vectors may not be comparable; "
                    "re-index to fix.",
                    row["value"], tag,
                )

    # ---- writes -----------------------------------------------------------
    def is_already_indexed(self, source_key: str) -> bool:
        """Return True if a document with this source_key was already indexed successfully."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM documents WHERE source_key=? AND status='INDEXED' LIMIT 1",
                (source_key,),
            ).fetchone()
        return row is not None

    def add_document(self, file_name: str, source_key: str, content_type: str) -> str:
        doc_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO documents(id, file_name, source_key, content_type, "
                "chunk_count, status, created_at_utc) VALUES(?,?,?,?,?,?,?)",
                (doc_id, file_name, source_key, content_type, 0, "PROCESSING", now),
            )
        return doc_id

    def add_chunks(
        self,
        document_id: str,
        file_name: str,
        source_key: str,
        rows: List[Tuple[str, str]],  # (page_or_section, text)
        embeddings: np.ndarray,
    ) -> int:
        if len(rows) != len(embeddings):
            raise ValueError("rows and embeddings length mismatch")
        payload = []
        for (page, text), vec in zip(rows, embeddings):
            payload.append(
                (
                    str(uuid.uuid4()),
                    document_id,
                    file_name,
                    source_key,
                    page,
                    text,
                    np.asarray(vec, dtype=np.float32).tobytes(),
                )
            )
        with self._lock, self._connect() as conn:
            conn.executemany(
                "INSERT INTO chunks(id, document_id, file_name, source_key, "
                "page_or_section, text, embedding) VALUES(?,?,?,?,?,?,?)",
                payload,
            )
        return len(payload)

    def finalize_document(self, document_id: str, chunk_count: int, status: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE documents SET chunk_count=?, status=? WHERE id=?",
                (chunk_count, status, document_id),
            )

    def add_findings(self, document_id: str, file_name: str, findings: list) -> int:
        """Store structured CTD/SCoRE findings derived from a document (see
        services.score_parser). Safe to call with an empty list — a no-op."""
        if not findings:
            return 0
        now = datetime.now(timezone.utc).isoformat()
        payload = [
            (
                str(uuid.uuid4()), document_id, file_name, f.id, f.section,
                f.title, f.substance, f.status, f.priority, f.summary, now,
            )
            for f in findings
        ]
        with self._lock, self._connect() as conn:
            conn.executemany(
                "INSERT INTO findings(id, document_id, file_name, finding_ref, "
                "section, title, substance, status, priority, summary, "
                "created_at_utc) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                payload,
            )
        return len(payload)

    def get_all_findings(self) -> List[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT finding_ref, file_name, section, title, substance, "
                "status, priority, summary FROM findings "
                "ORDER BY file_name, section"
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- reads ------------------------------------------------------------
    def list_documents(self) -> List[DocumentItem]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY created_at_utc DESC"
            ).fetchall()
        return [
            DocumentItem(
                id=r["id"],
                file_name=r["file_name"],
                source_key=r["source_key"],
                content_type=r["content_type"],
                chunk_count=r["chunk_count"],
                status=r["status"],
                created_at_utc=r["created_at_utc"],
            )
            for r in rows
        ]

    def counts(self) -> Tuple[int, int]:
        with self._connect() as conn:
            d = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
            c = conn.execute("SELECT COUNT(*) AS c FROM chunks").fetchone()["c"]
        return int(d), int(c)

    def clear(self) -> None:
        """Delete all indexed documents, chunks, and findings from the store.
        Used by the clear-and-reingest endpoint to reset the knowledge base."""
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM findings")
            conn.execute("DELETE FROM documents")
            conn.commit()
        import logging
        logging.getLogger(__name__).info("Knowledge base cleared (all documents and chunks removed)")

    def _load_matrix(self) -> Tuple[np.ndarray, List[sqlite3.Row]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT document_id, file_name, source_key, page_or_section, "
                "text, embedding FROM chunks"
            ).fetchall()
        if not rows:
            return np.zeros((0, self._dim), dtype=np.float32), []
        matrix = np.vstack(
            [np.frombuffer(r["embedding"], dtype=np.float32) for r in rows]
        )
        return matrix, rows

    def search(
        self, query_vec: np.ndarray, top_k: int, query_text: str = ""
    ) -> List[RetrievedChunk]:
        """Hybrid semantic + lexical retrieval.

        The local hashed embedding has an inherent noise floor (unrelated text
        can still show non-trivial cosine similarity from hash collisions).
        To counter that, this re-ranks a wider embedding-similarity candidate
        pool using a direct, un-hashed lexical overlap score against the
        actual query text, then blends the two: 60% semantic, 40% lexical.
        Passing an empty query_text degrades gracefully to pure semantic
        search (e.g. for callers that only have the vector).
        """
        matrix, rows = self._load_matrix()
        if matrix.shape[0] == 0:
            return []
        q = np.asarray(query_vec, dtype=np.float32)
        q_norm = np.linalg.norm(q)
        if q_norm > 0:
            q = q / q_norm
        m_norms = np.linalg.norm(matrix, axis=1)
        m_norms[m_norms == 0] = 1.0
        normed = matrix / m_norms[:, None]
        sem_scores = normed @ q
        sem_scores = np.clip(sem_scores, 0.0, 1.0)

        k = min(top_k, len(rows))

        if query_text.strip():
            # Widen the candidate pool so a lexically-strong chunk that the
            # noisy embedding ranked slightly lower still gets a fair re-rank.
            pool_size = min(len(rows), max(k * 5, 20))
            pool_idx = np.argpartition(-sem_scores, pool_size - 1)[:pool_size]

            query_tokens = lexical.token_set(query_text)
            hybrid_scores = np.zeros(len(pool_idx), dtype=np.float64)
            for pos, i in enumerate(pool_idx):
                lex = lexical.overlap_score(query_tokens, rows[int(i)]["text"])
                hybrid_scores[pos] = 0.6 * float(sem_scores[int(i)]) + 0.4 * lex

            order = np.argsort(-hybrid_scores)[:k]
            top_idx = pool_idx[order]
            final_scores = hybrid_scores[order]
        else:
            top_idx = np.argpartition(-sem_scores, k - 1)[:k]
            top_idx = top_idx[np.argsort(-sem_scores[top_idx])]
            final_scores = sem_scores[top_idx]

        results: List[RetrievedChunk] = []
        for pos, i in enumerate(top_idx):
            r = rows[int(i)]
            results.append(
                RetrievedChunk(
                    document_id=r["document_id"],
                    file_name=r["file_name"],
                    source_key=r["source_key"],
                    page_or_section=r["page_or_section"],
                    text=r["text"],
                    score=float(max(0.0, min(1.0, final_scores[pos]))),
                )
            )
        return results


_store: Optional[VectorStore] = None
_store_lock = threading.Lock()


def get_store() -> VectorStore:
    """Lazily construct the singleton store once the embedding dim is known."""
    global _store
    if _store is not None:
        return _store
    with _store_lock:
        if _store is None:
            from . import embeddings  # local import to avoid cycle

            s = get_settings()
            db_path = os.path.join(s.data_dir, "sahpra_index.db")
            _store = VectorStore(
                db_path=db_path,
                dim=embeddings.dimension(),
                provider=embeddings.provider(),
            )
    return _store
