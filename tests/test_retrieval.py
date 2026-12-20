"""Tests for SQLite FTS5 BM25, local vector search, and Reciprocal Rank Fusion."""

from __future__ import annotations

from pathlib import Path

from hybrid_rag_eval.chunking import chunk_document
from hybrid_rag_eval.corpus import load_corpus_dir
from hybrid_rag_eval.models import Chunk, Document, RetrievedChunk
from hybrid_rag_eval.providers.embeddings import LocalSemanticEmbedder
from hybrid_rag_eval.retrieval import HybridRetriever, reciprocal_rank_fusion
from hybrid_rag_eval.store import SQLiteHybridStore, build_fts5_query

CORPUS_DIR = Path(__file__).resolve().parents[1] / "data" / "corpus"


def test_fts5_query_builder_preserves_codes_and_strips_dangerous_syntax() -> None:
    q = build_fts5_query('What does "ERR-4092" or CL-4.2 mean?')
    assert '"ERR-4092"' in q
    assert '"CL-4.2"' in q
    assert " OR " in q


def test_bm25_exact_code_and_vector_semantic_complementary_strengths() -> None:
    store = SQLiteHybridStore(":memory:")
    embedder = LocalSemanticEmbedder()
    retriever = HybridRetriever(store=store, embedder=embedder)

    for doc in load_corpus_dir(CORPUS_DIR):
        chunks = chunk_document(doc, strategy="section_aware")
        vectors = embedder.embed_documents([c.text for c in chunks])
        store.upsert_document(doc, chunks, vectors)

    # Exact error code query: BM25 & Hybrid must rank PDV-504 #1
    bm25_hits = retriever.retrieve(
        "O que fazer quando aparece o código PDV-504?", mode="bm25", top_k=3
    )
    assert bm25_hits
    assert "PDV-504" in bm25_hits[0].chunk.text

    # Paraphrased semantic query in PT-BR without exact code: Vector ranks Clique e Retire in top 3
    vec_hits = retriever.retrieve(
        (
            "Em quantas horas um pedido Clique e Retire fica pronto na filial "
            "e por quantos dias fica guardado?"
        ),
        mode="vector",
        top_k=3,
    )
    assert any("4 horas úteis" in hit.chunk.text for hit in vec_hits)

    hybrid_hits = retriever.retrieve(
        "No controle PER-02, a partir de qual valor o cancelamento exige senha do gerente?",
        mode="hybrid",
        top_k=3,
    )
    assert hybrid_hits
    assert "PER-02" in hybrid_hits[0].chunk.text
    assert hybrid_hits[0].bm25_rank is not None
    assert hybrid_hits[0].vector_rank is not None
    assert hybrid_hits[0].chunk.page_start == 2

    store.close()


def test_upsert_replaces_existing_document_cleanly() -> None:
    store = SQLiteHybridStore(":memory:")
    embedder = LocalSemanticEmbedder()

    doc_v1 = Document(doc_id="d1", title="Policy", content="# Policy\n\n## A\nOld text alpha.")
    c1 = chunk_document(doc_v1, strategy="section_aware")
    store.upsert_document(doc_v1, c1, embedder.embed_documents([c.text for c in c1]))
    assert store.stats() == (1, 1)

    doc_v2 = Document(
        doc_id="d1",
        title="Policy",
        content="# Policy\n\n## A\nUpdated text.\n\n## B\nSecond section.",
    )
    c2 = chunk_document(doc_v2, strategy="section_aware")
    store.upsert_document(doc_v2, c2, embedder.embed_documents([c.text for c in c2]))
    assert store.stats() == (1, 2)
    assert store.search_bm25("alpha") == []
    store.close()


def test_reciprocal_rank_fusion_math_and_ranking() -> None:
    c_a = Chunk(chunk_id="a", doc_id="d", text="alpha", strategy="section_aware", order_index=0)
    c_b = Chunk(chunk_id="b", doc_id="d", text="beta", strategy="section_aware", order_index=1)
    c_c = Chunk(chunk_id="c", doc_id="d", text="gamma", strategy="section_aware", order_index=2)

    bm25 = [
        RetrievedChunk(chunk=c_a, score=5.0, bm25_rank=1, bm25_score=5.0),
        RetrievedChunk(chunk=c_b, score=3.0, bm25_rank=2, bm25_score=3.0),
    ]
    vector = [
        RetrievedChunk(chunk=c_b, score=0.9, vector_rank=1, vector_score=0.9),
        RetrievedChunk(chunk=c_c, score=0.8, vector_rank=2, vector_score=0.8),
    ]

    fused = reciprocal_rank_fusion(bm25, vector, rrf_k=60, top_k=3)
    # Chunk b appears in both lists (rank 2 + rank 1), so it must win.
    assert [item.chunk.chunk_id for item in fused] == ["b", "a", "c"]
    assert abs(fused[0].score - (1 / 62 + 1 / 61)) < 1e-9
    assert fused[0].bm25_rank == 2
    assert fused[0].vector_rank == 1
