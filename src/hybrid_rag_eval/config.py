"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings for storage, retrieval, and model providers."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Storage and retrieval defaults
    rag_db_path: str = Field(default="data/index/rag.sqlite3")
    rag_chunking_strategy: Literal["section_aware", "fixed_size"] = Field(default="section_aware")
    rag_default_retrieval_mode: Literal["bm25", "vector", "hybrid"] = Field(default="hybrid")
    rag_rrf_k: int = Field(default=60, ge=1, le=500)
    rag_bm25_weight: float = Field(default=1.0, gt=0.0)
    rag_vector_weight: float = Field(default=1.0, gt=0.0)
    rag_fixed_chunk_size: int = Field(default=420, ge=100, le=4000)
    rag_fixed_chunk_overlap: int = Field(default=60, ge=0, le=1000)
    rag_section_max_chars: int = Field(default=1400, ge=200, le=5000)

    # Provider selection
    embedding_provider: Literal["local", "gemini", "vertex_ai", "azure_openai"] = Field(
        default="local"
    )
    llm_provider: Literal["local", "gemini", "vertex_ai", "azure_openai"] = Field(default="local")

    # Gemini Developer API
    gemini_api_key: str = Field(default="")
    gemini_embedding_model: str = Field(default="text-embedding-004")
    gemini_generation_model: str = Field(default="gemini-2.5-flash")

    # Google Cloud Vertex AI
    vertex_project_id: str = Field(default="")
    vertex_location: str = Field(default="us-central1")
    vertex_access_token: str = Field(default="")
    vertex_embedding_model: str = Field(default="text-embedding-004")
    vertex_generation_model: str = Field(default="gemini-2.5-flash")

    # Azure OpenAI
    azure_openai_endpoint: str = Field(default="")
    azure_openai_api_key: str = Field(default="")
    azure_openai_api_version: str = Field(default="2024-10-21")
    azure_openai_embedding_deployment: str = Field(default="text-embedding-3-small")
    azure_openai_chat_deployment: str = Field(default="gpt-4o-mini")

    # Grounding & verification thresholds
    min_support_score: float = Field(default=0.22, ge=0.0, le=1.0)
    min_retrieval_confidence: float = Field(default=0.30, ge=0.0, le=1.0)
