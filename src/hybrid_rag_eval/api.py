"""FastAPI HTTP service exposing /health, /ingest, and /query endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from hybrid_rag_eval import __version__
from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.corpus import load_pdf_bytes
from hybrid_rag_eval.models import (
    ChunkingStrategy,
    HealthResponse,
    IngestRequest,
    IngestResponse,
    QueryRequest,
    QueryResult,
)
from hybrid_rag_eval.pipeline import RAGPipeline


def create_app(
    *,
    settings: Settings | None = None,
    pipeline: RAGPipeline | None = None,
) -> FastAPI:
    """Create a configured FastAPI instance (injectable pipeline for tests)."""
    resolved_settings = settings or (pipeline.settings if pipeline else Settings())
    owns_pipeline = pipeline is None
    active_pipeline = pipeline or RAGPipeline(settings=resolved_settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if owns_pipeline:
                active_pipeline.close()

    app = FastAPI(
        title="Hybrid RAG Eval API",
        version=__version__,
        description=(
            "Hybrid retrieval (SQLite FTS5 BM25 + Vector + RRF) with mandatory "
            "sentence-level citation verification."
        ),
        lifespan=lifespan,
    )
    app.state.pipeline = active_pipeline

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        docs_count, chunks_count = active_pipeline.store.stats()
        return HealthResponse(
            status="ok",
            documents_indexed=docs_count,
            chunks_indexed=chunks_count,
            embedding_provider=active_pipeline.embedder.name,
            llm_provider=active_pipeline.llm.name,
            default_retrieval_mode=active_pipeline.settings.rag_default_retrieval_mode,
        )

    @app.post("/ingest", response_model=IngestResponse)
    def ingest(payload: IngestRequest) -> IngestResponse:
        docs_ingested, chunks_indexed = active_pipeline.ingest_documents(
            payload.documents,
            strategy=payload.strategy,
            reset=payload.reset,
        )
        return IngestResponse(
            documents_ingested=docs_ingested,
            chunks_indexed=chunks_indexed,
            strategy=payload.strategy,
        )

    @app.post("/ingest/pdf", response_model=IngestResponse)
    async def ingest_pdf(
        file: UploadFile = File(...),
        strategy: ChunkingStrategy = Form(default="section_aware"),
        reset: bool = Form(default=False),
    ) -> IngestResponse:
        filename = file.filename or "document.pdf"
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only .pdf uploads are supported.")
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")
        document = load_pdf_bytes(raw_bytes, filename=filename)
        docs_ingested, chunks_indexed = active_pipeline.ingest_documents(
            [document],
            strategy=strategy,
            reset=reset,
        )
        return IngestResponse(
            documents_ingested=docs_ingested,
            chunks_indexed=chunks_indexed,
            strategy=strategy,
        )

    @app.post("/query", response_model=QueryResult)
    def query(payload: QueryRequest) -> QueryResult:
        _, chunks_count = active_pipeline.store.stats()
        if chunks_count == 0:
            raise HTTPException(
                status_code=400,
                detail="Index is empty. Ingest documents via POST /ingest before querying.",
            )
        return active_pipeline.query(
            payload.question,
            mode=payload.mode,
            top_k=payload.top_k,
            rrf_k=payload.rrf_k,
        )

    return app


app = create_app()
