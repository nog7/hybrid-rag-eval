"""Hybrid retrieval orchestration with Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from hybrid_rag_eval.models import RetrievalMode, RetrievedChunk
from hybrid_rag_eval.store import SQLiteHybridStore
from hybrid_rag_eval.text_utils import INLINE_CODE_RE


class EmbeddingProvider(Protocol):
    """Protocol implemented by local and cloud embedding adapters."""

    name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def reciprocal_rank_fusion(
    bm25_results: Sequence[RetrievedChunk],
    vector_results: Sequence[RetrievedChunk],
    *,
    rrf_k: int = 60,
    bm25_weight: float = 1.0,
    vector_weight: float = 1.0,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Fuse lexical and semantic ranked lists via weighted Reciprocal Rank Fusion."""
    fused: dict[str, RetrievedChunk] = {}
    scores: dict[str, float] = {}

    for rank, item in enumerate(bm25_results, start=1):
        cid = item.chunk.chunk_id
        scores[cid] = scores.get(cid, 0.0) + (bm25_weight / (rrf_k + rank))
        fused[cid] = RetrievedChunk(
            chunk=item.chunk,
            score=scores[cid],
            bm25_rank=rank,
            bm25_score=item.bm25_score,
            vector_rank=None,
            vector_score=None,
        )

    for rank, item in enumerate(vector_results, start=1):
        cid = item.chunk.chunk_id
        scores[cid] = scores.get(cid, 0.0) + (vector_weight / (rrf_k + rank))
        if cid in fused:
            existing = fused[cid]
            fused[cid] = existing.model_copy(
                update={
                    "score": scores[cid],
                    "vector_rank": rank,
                    "vector_score": item.vector_score,
                }
            )
        else:
            fused[cid] = RetrievedChunk(
                chunk=item.chunk,
                score=scores[cid],
                bm25_rank=None,
                bm25_score=None,
                vector_rank=rank,
                vector_score=item.vector_score,
            )

    ranked = sorted(
        fused.values(),
        key=lambda item: (
            item.score,
            -(item.bm25_rank or 10_000),
            -(item.vector_rank or 10_000),
        ),
        reverse=True,
    )
    return ranked[:top_k]


class HybridRetriever:
    """Runs BM25, vector, or hybrid (RRF) retrieval over SQLiteHybridStore."""

    def __init__(
        self,
        store: SQLiteHybridStore,
        embedder: EmbeddingProvider,
        *,
        bm25_weight: float = 1.0,
        vector_weight: float = 1.0,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.bm25_weight = bm25_weight
        self.vector_weight = vector_weight

    def retrieve(
        self,
        query: str,
        *,
        mode: RetrievalMode = "hybrid",
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> list[RetrievedChunk]:
        candidate_k = max(top_k * 3, 15)

        if mode == "bm25":
            return self.store.search_bm25(query, limit=top_k)

        if mode == "vector":
            q_vec = self.embedder.embed_query(query)
            return self.store.search_vector(q_vec, limit=top_k)

        if mode == "hybrid":
            bm25_hits = self.store.search_bm25(query, limit=candidate_k)
            q_vec = self.embedder.embed_query(query)
            vector_hits = self.store.search_vector(q_vec, limit=candidate_k)
            # Query-adaptive RRF: preserve exact lexical top-1 when structured codes appear.
            has_explicit_code = bool(INLINE_CODE_RE.search(query))
            eff_bm25_w = self.bm25_weight * (3.0 if has_explicit_code else 1.0)
            eff_vec_w = self.vector_weight * (0.2 if has_explicit_code else 1.0)
            eff_rrf_k = min(rrf_k, 10) if has_explicit_code else rrf_k
            return reciprocal_rank_fusion(
                bm25_hits,
                vector_hits,
                rrf_k=eff_rrf_k,
                bm25_weight=eff_bm25_w,
                vector_weight=eff_vec_w,
                top_k=top_k,
            )

        raise ValueError(f"Unsupported retrieval mode: {mode}")
