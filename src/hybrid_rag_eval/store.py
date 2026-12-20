"""SQLite storage layer combining FTS5 BM25 lexical search and dense vector cosine search."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from array import array
from collections.abc import Sequence
from pathlib import Path

from hybrid_rag_eval.models import Chunk, Document, RetrievedChunk

# Preserve alphanumeric codes with hyphens, dots, and underscores (e.g., CL-4.2, ERR-4092, 99.95%)
_QUERY_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-._][A-Za-z0-9]+)*")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "there",
        "these",
        "they",
        "this",
        "to",
        "under",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
    }
)


class SQLiteHybridStore:
    """Single-file SQLite store with FTS5 BM25 index and float32 vector table."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    doc_title TEXT NOT NULL,
                    section_path TEXT NOT NULL,
                    text TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    order_index INTEGER NOT NULL,
                    metadata_json TEXT NOT NULL
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    chunk_id UNINDEXED,
                    doc_title,
                    section_path,
                    text,
                    tokenize="unicode61 tokenchars '-._'"
                );

                CREATE TABLE IF NOT EXISTS chunk_embeddings (
                    chunk_id TEXT PRIMARY KEY,
                    dims INTEGER NOT NULL,
                    vector_blob BLOB NOT NULL
                );
                """
            )

    def close(self) -> None:
        self._conn.close()

    def reset(self) -> None:
        """Delete all documents, chunks, FTS entries, and embeddings."""
        with self._conn:
            self._conn.execute("DELETE FROM documents")
            self._conn.execute("DELETE FROM chunks")
            self._conn.execute("DELETE FROM chunks_fts")
            self._conn.execute("DELETE FROM chunk_embeddings")

    def upsert_document(
        self,
        document: Document,
        chunks: Sequence[Chunk],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Replace any prior chunks for `document.doc_id` and store new chunks + embeddings."""
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have identical lengths")

        with self._conn:
            existing_ids = [
                row["chunk_id"]
                for row in self._conn.execute(
                    "SELECT chunk_id FROM chunks WHERE doc_id = ?", (document.doc_id,)
                )
            ]
            if existing_ids:
                placeholders = ",".join("?" for _ in existing_ids)
                self._conn.execute(
                    f"DELETE FROM chunks_fts WHERE chunk_id IN ({placeholders})", existing_ids
                )
                self._conn.execute(
                    f"DELETE FROM chunk_embeddings WHERE chunk_id IN ({placeholders})", existing_ids
                )
                self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (document.doc_id,))

            self._conn.execute(
                """
                INSERT OR REPLACE INTO documents (doc_id, title, source, metadata_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    document.doc_id,
                    document.title,
                    document.source,
                    json.dumps(document.metadata),
                ),
            )

            for chunk, vector in zip(chunks, embeddings, strict=True):
                self._conn.execute(
                    """
                    INSERT INTO chunks (
                        chunk_id, doc_id, doc_title, section_path, text,
                        strategy, order_index, metadata_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk.chunk_id,
                        chunk.doc_id,
                        chunk.doc_title,
                        chunk.section_path,
                        chunk.text,
                        chunk.strategy,
                        chunk.order_index,
                        json.dumps(chunk.metadata),
                    ),
                )
                self._conn.execute(
                    """
                    INSERT INTO chunks_fts (chunk_id, doc_title, section_path, text)
                    VALUES (?, ?, ?, ?)
                    """,
                    (chunk.chunk_id, chunk.doc_title, chunk.section_path, chunk.text),
                )
                vec_bytes = array("f", vector).tobytes()
                self._conn.execute(
                    """
                    INSERT INTO chunk_embeddings (chunk_id, dims, vector_blob)
                    VALUES (?, ?, ?)
                    """,
                    (chunk.chunk_id, len(vector), vec_bytes),
                )

        return len(chunks)

    def search_bm25(self, query: str, limit: int = 10) -> list[RetrievedChunk]:
        """Lexical BM25 retrieval backed by SQLite FTS5."""
        fts_query = build_fts5_query(query)
        if not fts_query:
            return []

        rows = self._conn.execute(
            """
            SELECT
                c.chunk_id,
                c.doc_id,
                c.doc_title,
                c.section_path,
                c.text,
                c.strategy,
                c.order_index,
                c.metadata_json,
                bm25(chunks_fts, 0.0, 0.4, 1.8, 1.0) AS raw_bm25
            FROM chunks_fts
            JOIN chunks c ON c.chunk_id = chunks_fts.chunk_id
            WHERE chunks_fts MATCH ?
            ORDER BY raw_bm25 ASC
            LIMIT ?
            """,
            (fts_query, limit),
        ).fetchall()

        results: list[RetrievedChunk] = []
        for rank, row in enumerate(rows, start=1):
            # SQLite FTS5 bm25() returns negative scores (more negative = stronger match).
            bm25_score = max(0.0, -float(row["raw_bm25"]))
            results.append(
                RetrievedChunk(
                    chunk=_row_to_chunk(row),
                    score=bm25_score,
                    bm25_rank=rank,
                    bm25_score=bm25_score,
                )
            )
        return results

    def search_vector(
        self, query_vector: Sequence[float], limit: int = 10
    ) -> list[RetrievedChunk]:
        """Exact cosine similarity search over float32 embeddings stored in SQLite."""
        query_norm = _l2_norm(query_vector)
        if query_norm == 0.0:
            return []

        rows = self._conn.execute(
            """
            SELECT
                c.chunk_id,
                c.doc_id,
                c.doc_title,
                c.section_path,
                c.text,
                c.strategy,
                c.order_index,
                c.metadata_json,
                e.vector_blob
            FROM chunk_embeddings e
            JOIN chunks c ON c.chunk_id = e.chunk_id
            """
        ).fetchall()

        scored: list[tuple[float, sqlite3.Row]] = []
        for row in rows:
            vec = array("f")
            vec.frombytes(row["vector_blob"])
            if len(vec) != len(query_vector):
                continue
            sim = _cosine_similarity(query_vector, query_norm, vec)
            scored.append((sim, row))

        scored.sort(key=lambda item: item[0], reverse=True)
        results: list[RetrievedChunk] = []
        for rank, (sim, row) in enumerate(scored[:limit], start=1):
            results.append(
                RetrievedChunk(
                    chunk=_row_to_chunk(row),
                    score=sim,
                    vector_rank=rank,
                    vector_score=sim,
                )
            )
        return results

    def stats(self) -> tuple[int, int]:
        """Return (documents_indexed, chunks_indexed)."""
        doc_count = int(self._conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
        chunk_count = int(self._conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
        return doc_count, chunk_count


def build_fts5_query(query: str) -> str:
    """Convert raw user query into a safe FTS5 OR query preserving exact codes."""
    raw_tokens = _QUERY_TOKEN_RE.findall(query)
    filtered: list[str] = []
    seen: set[str] = set()
    for token in raw_tokens:
        lower = token.lower()
        if lower in _STOPWORDS and "-" not in token and "." not in token:
            continue
        if len(lower) < 2 and not lower.isdigit():
            continue
        if lower not in seen:
            seen.add(lower)
            filtered.append(token)

    if not filtered:
        filtered = [t for t in raw_tokens if t]

    escaped = [f'"{tok.replace(chr(34), "")}"' for tok in filtered if tok.replace('"', "")]
    return " OR ".join(escaped)


def _row_to_chunk(row: sqlite3.Row) -> Chunk:
    return Chunk(
        chunk_id=row["chunk_id"],
        doc_id=row["doc_id"],
        doc_title=row["doc_title"],
        section_path=row["section_path"],
        text=row["text"],
        strategy=row["strategy"],
        order_index=int(row["order_index"]),
        metadata=json.loads(row["metadata_json"]),
    )


def _l2_norm(vec: Sequence[float]) -> float:
    return math.sqrt(sum(v * v for v in vec))


def _cosine_similarity(
    query_vec: Sequence[float], query_norm: float, doc_vec: Sequence[float]
) -> float:
    doc_norm = _l2_norm(doc_vec)
    if doc_norm == 0.0:
        return 0.0
    dot = sum(a * b for a, b in zip(query_vec, doc_vec, strict=True))
    return dot / (query_norm * doc_norm)
