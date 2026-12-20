"""End-to-end RAG pipeline combining ingestion, hybrid retrieval, generation, and verification."""

from __future__ import annotations

import time
from collections.abc import Sequence

from hybrid_rag_eval.chunking import chunk_document
from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.models import (
    ChunkingStrategy,
    CitationDetail,
    Document,
    QueryResult,
    RetrievalMode,
)
from hybrid_rag_eval.providers import (
    LLMProvider,
    build_embedding_provider,
    build_llm_provider,
)
from hybrid_rag_eval.retrieval import EmbeddingProvider, HybridRetriever
from hybrid_rag_eval.store import SQLiteHybridStore
from hybrid_rag_eval.verifier import verify_citations


class RAGPipeline:
    """High-level facade used by the FastAPI service, CLI, and offline evaluation suite."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        store: SQLiteHybridStore | None = None,
        embedder: EmbeddingProvider | None = None,
        llm: LLMProvider | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self.store = store or SQLiteHybridStore(self.settings.rag_db_path)
        self.embedder = embedder or build_embedding_provider(self.settings)
        self.llm = llm or build_llm_provider(self.settings)
        self.retriever = HybridRetriever(
            store=self.store,
            embedder=self.embedder,
            bm25_weight=self.settings.rag_bm25_weight,
            vector_weight=self.settings.rag_vector_weight,
        )

    def close(self) -> None:
        self.store.close()

    def ingest_documents(
        self,
        documents: Sequence[Document],
        *,
        strategy: ChunkingStrategy | None = None,
        reset: bool = False,
    ) -> tuple[int, int]:
        """Chunk, embed, and index documents. Returns (docs_ingested, chunks_indexed)."""
        chosen_strategy = strategy or self.settings.rag_chunking_strategy
        if reset:
            self.store.reset()

        total_chunks = 0
        for doc in documents:
            chunks = chunk_document(
                doc,
                strategy=chosen_strategy,
                fixed_chunk_size=self.settings.rag_fixed_chunk_size,
                fixed_chunk_overlap=self.settings.rag_fixed_chunk_overlap,
                section_max_chars=self.settings.rag_section_max_chars,
            )
            if not chunks:
                continue
            embeddings = self.embedder.embed_documents([c.text for c in chunks])
            total_chunks += self.store.upsert_document(doc, chunks, embeddings)

        return len(documents), total_chunks

    def query(
        self,
        question: str,
        *,
        mode: RetrievalMode | None = None,
        top_k: int = 5,
        rrf_k: int | None = None,
    ) -> QueryResult:
        """Execute retrieval -> grounded generation -> citation verification."""
        started = time.perf_counter()
        active_mode = mode or self.settings.rag_default_retrieval_mode
        active_rrf_k = rrf_k or self.settings.rag_rrf_k

        retrieved = self.retriever.retrieve(
            question,
            mode=active_mode,
            top_k=top_k,
            rrf_k=active_rrf_k,
        )
        answer = self.llm.generate_grounded_answer(question, retrieved)
        verification = verify_citations(
            answer,
            retrieved,
            min_support_score=self.settings.min_support_score,
        )

        cited_ids_ordered: list[str] = []
        for check in verification.checks:
            for cid in check.cited_chunk_ids:
                if cid not in cited_ids_ordered:
                    cited_ids_ordered.append(cid)

        retrieved_by_id = {rc.chunk.chunk_id: rc.chunk for rc in retrieved}
        citations = [
            CitationDetail(
                chunk_id=cid,
                doc_id=retrieved_by_id[cid].doc_id,
                doc_title=retrieved_by_id[cid].doc_title,
                section_path=retrieved_by_id[cid].section_path,
                page_start=retrieved_by_id[cid].page_start,
                page_end=retrieved_by_id[cid].page_end,
                excerpt=retrieved_by_id[cid].text[:240],
            )
            for cid in cited_ids_ordered
            if cid in retrieved_by_id
        ]

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return QueryResult(
            question=question,
            mode=active_mode,
            answer=answer,
            abstained=verification.abstained,
            citations=citations,
            verification=verification,
            retrieved=retrieved,
            latency_ms=round(elapsed_ms, 2),
        )
