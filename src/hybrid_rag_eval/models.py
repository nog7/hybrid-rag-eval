"""Core domain models for documents, chunks, retrieval, citations, and API payloads."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ChunkingStrategy = Literal["section_aware", "fixed_size"]
RetrievalMode = Literal["bm25", "vector", "hybrid"]


class Document(BaseModel):
    """Raw input document to be chunked and indexed."""

    doc_id: str = Field(..., min_length=1, description="Stable unique document identifier.")
    title: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)
    source: str = Field(default="inline")
    metadata: dict[str, Any] = Field(default_factory=dict)


class Chunk(BaseModel):
    """Indexed text segment with structural and PDF page provenance."""

    chunk_id: str = Field(..., min_length=1)
    doc_id: str = Field(..., min_length=1)
    doc_title: str = Field(default="")
    section_path: str = Field(default="root")
    text: str = Field(..., min_length=1)
    strategy: ChunkingStrategy
    order_index: int = Field(ge=0)
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievedChunk(BaseModel):
    """Chunk returned by a retriever with transparent scoring breakdown."""

    chunk: Chunk
    score: float
    bm25_rank: int | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    vector_score: float | None = None


class SentenceCitationCheck(BaseModel):
    """Verification outcome for a single sentence in a generated answer."""

    sentence: str
    cited_chunk_ids: list[str] = Field(default_factory=list)
    missing_citation: bool = False
    invalid_chunk_ids: list[str] = Field(default_factory=list)
    support_score: float = Field(default=0.0, ge=0.0, le=1.0)
    supported: bool = False


class CitationVerification(BaseModel):
    """Aggregate citation and grounding verification report for an answer."""

    passed: bool
    abstained: bool = False
    total_sentences: int = 0
    valid_cited_sentences: int = 0
    invalid_citations: list[str] = Field(default_factory=list)
    unsupported_sentences: list[str] = Field(default_factory=list)
    citation_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    mean_support_score: float = Field(default=0.0, ge=0.0, le=1.0)
    checks: list[SentenceCitationCheck] = Field(default_factory=list)


class CitationDetail(BaseModel):
    """Resolved citation metadata returned to callers."""

    chunk_id: str
    doc_id: str
    doc_title: str
    section_path: str
    page_start: int | None = None
    page_end: int | None = None
    excerpt: str


class QueryResult(BaseModel):
    """End-to-end RAG response including answer, citations, verification, and latency."""

    question: str
    mode: RetrievalMode
    answer: str
    abstained: bool
    citations: list[CitationDetail] = Field(default_factory=list)
    verification: CitationVerification
    retrieved: list[RetrievedChunk] = Field(default_factory=list)
    latency_ms: float = Field(ge=0.0)


# --- API Request / Response Models ---


class IngestRequest(BaseModel):
    """Payload for POST /ingest."""

    documents: list[Document] = Field(..., min_length=1)
    strategy: ChunkingStrategy = Field(default="section_aware")
    reset: bool = Field(
        default=False,
        description="If true, clears the existing index before ingesting.",
    )


class IngestResponse(BaseModel):
    """Response for POST /ingest."""

    documents_ingested: int
    chunks_indexed: int
    strategy: ChunkingStrategy


class QueryRequest(BaseModel):
    """Payload for POST /query."""

    question: str = Field(..., min_length=2)
    mode: RetrievalMode = Field(default="hybrid")
    top_k: int = Field(default=5, ge=1, le=20)
    rrf_k: int = Field(default=60, ge=1, le=500)


class HealthResponse(BaseModel):
    """Response for GET /health."""

    status: Literal["ok"] = "ok"
    documents_indexed: int
    chunks_indexed: int
    embedding_provider: str
    llm_provider: str
    default_retrieval_mode: RetrievalMode
