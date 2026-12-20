"""Unit tests for cloud provider REST adapters using httpx.MockTransport (no network)."""

from __future__ import annotations

import json

import httpx
import pytest

from hybrid_rag_eval.models import Chunk, RetrievedChunk
from hybrid_rag_eval.providers.embeddings import (
    AzureOpenAIEmbeddingProvider,
    GeminiEmbeddingProvider,
    VertexAIEmbeddingProvider,
)
from hybrid_rag_eval.providers.llm import (
    AzureOpenAILLMProvider,
    GeminiLLMProvider,
    VertexAILLMProvider,
)


def _mock_context() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk=Chunk(
                chunk_id="doc::sec::000",
                doc_id="doc",
                text="Invoices are due within 30 calendar days.",
                strategy="section_aware",
                order_index=0,
            ),
            score=1.0,
        )
    ]


def test_gemini_embedding_and_llm_adapters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "embedContent" in str(request.url):
            body = json.loads(request.content.decode())
            assert body["taskType"] in {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}
            return httpx.Response(200, json={"embedding": {"values": [0.1, 0.2, 0.3]}})
        if "generateContent" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"text": "Invoices are due within 30 days [doc::sec::000]."}
                                ]
                            }
                        }
                    ]
                },
            )
        raise AssertionError(f"Unexpected URL: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    emb = GeminiEmbeddingProvider(api_key="test-key", client=client)
    llm = GeminiLLMProvider(api_key="test-key", client=client)

    assert emb.embed_query("payment terms") == [0.1, 0.2, 0.3]
    assert emb.embed_documents(["a", "b"]) == [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]]
    assert "[doc::sec::000]" in llm.generate_grounded_answer("When due?", _mock_context())


def test_vertex_ai_embedding_and_llm_adapters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer fake-token"
        if str(request.url).endswith(":predict"):
            return httpx.Response(
                200,
                json={"predictions": [{"embeddings": {"values": [0.5, 0.5]}}]},
            )
        if str(request.url).endswith(":generateContent"):
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": "Due in 30 days [doc::sec::000]."}]}}
                    ]
                },
            )
        raise AssertionError(f"Unexpected URL: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    emb = VertexAIEmbeddingProvider(
        project_id="my-proj", location="us-central1", access_token="fake-token", client=client
    )
    llm = VertexAILLMProvider(
        project_id="my-proj", location="us-central1", access_token="fake-token", client=client
    )

    assert emb.embed_query("test") == [0.5, 0.5]
    assert "[doc::sec::000]" in llm.generate_grounded_answer("When due?", _mock_context())


def test_azure_openai_embedding_and_llm_adapters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["api-key"] == "azure-key"
        if "/embeddings" in str(request.url):
            return httpx.Response(
                200,
                json={"data": [{"index": 0, "embedding": [0.9, 0.1]}]},
            )
        if "/chat/completions" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {"message": {"content": "Due within 30 calendar days [doc::sec::000]."}}
                    ]
                },
            )
        raise AssertionError(f"Unexpected URL: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    emb = AzureOpenAIEmbeddingProvider(
        endpoint="https://demo.openai.azure.com",
        api_key="azure-key",
        deployment="embed-dep",
        client=client,
    )
    llm = AzureOpenAILLMProvider(
        endpoint="https://demo.openai.azure.com",
        api_key="azure-key",
        deployment="chat-dep",
        client=client,
    )

    assert emb.embed_query("test") == [0.9, 0.1]
    assert "[doc::sec::000]" in llm.generate_grounded_answer("When due?", _mock_context())


def test_provider_credential_guards() -> None:
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        GeminiEmbeddingProvider(api_key="")
    with pytest.raises(ValueError, match="VERTEX_PROJECT_ID"):
        VertexAILLMProvider(project_id="", location="us-central1", access_token="")
    with pytest.raises(ValueError, match="AZURE_OPENAI_ENDPOINT"):
        AzureOpenAILLMProvider(endpoint="", api_key="", deployment="")
