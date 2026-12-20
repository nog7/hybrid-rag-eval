"""Provedores de embeddings: proxy semântico local determinístico + Gemini, Vertex AI e Azure."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence

import httpx

from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.retrieval import EmbeddingProvider
from hybrid_rag_eval.text_utils import (
    OPAQUE_CODE_RE,
    STOPWORDS,
    TOKEN_RE,
    WORD_TO_CONCEPTS,
    stem_word,
    strip_accents,
)


class LocalSemanticEmbedder:
    """Deterministic, zero-dependency semantic proxy embedder for offline CI & evals.

    Combines PT-BR/EN semantic concept projections, stemmed word hashes, and character n-grams
    while down-weighting opaque clause/error IDs to reflect real dense-retriever behavior.
    """

    name = "local"

    def __init__(self, dims: int = 256) -> None:
        self.dims = dims

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dims
        raw_tokens = TOKEN_RE.findall(text)

        for raw in raw_tokens:
            # Dense embeddings struggle with opaque alphanumeric identifiers like CL-4.2 / ERR-4092.
            if OPAQUE_CODE_RE.match(raw):
                self._add_feature(vec, f"code:{raw.lower()}", weight=0.10)
                continue

            folded = strip_accents(raw.lower())
            if folded in STOPWORDS or len(folded) < 2:
                continue

            # Concept projection (strongest semantic signal for paraphrased queries)
            stemmed = stem_word(folded)
            concepts = WORD_TO_CONCEPTS.get(folded, [])
            if not concepts:
                concepts = WORD_TO_CONCEPTS.get(stemmed, [])
            for concept in concepts:
                self._add_feature(vec, concept, weight=2.5)

            # Stemmed lexical component
            self._add_feature(vec, f"stem:{stemmed}", weight=1.0)

            # Character 4-grams for morphological similarity
            if len(folded) >= 4:
                padded = f"^{folded}$"
                for i in range(len(padded) - 3):
                    self._add_feature(vec, f"ng:{padded[i : i + 4]}", weight=0.22)

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec

    def _add_feature(self, vec: list[float], feature: str, weight: float) -> None:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % self.dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight


class GeminiEmbeddingProvider:
    """Google Gemini Developer API embedding adapter (REST)."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-004",
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when EMBEDDING_PROVIDER=gemini")
        self.api_key = api_key
        self.model = model
        self._client = client or httpx.Client(timeout=timeout)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(t, task_type="RETRIEVAL_DOCUMENT") for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text, task_type="RETRIEVAL_QUERY")

    def _embed_one(self, text: str, *, task_type: str) -> list[float]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:embedContent?key={self.api_key}"
        )
        payload = {
            "model": f"models/{self.model}",
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
        }
        response = self._client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        return [float(x) for x in data["embedding"]["values"]]


class VertexAIEmbeddingProvider:
    """Google Cloud Vertex AI embedding adapter (REST)."""

    name = "vertex_ai"

    def __init__(
        self,
        project_id: str,
        location: str,
        access_token: str,
        model: str = "text-embedding-004",
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not project_id or not access_token:
            raise ValueError(
                "VERTEX_PROJECT_ID and VERTEX_ACCESS_TOKEN are required for vertex_ai"
            )
        self.project_id = project_id
        self.location = location
        self.access_token = access_token
        self.model = model
        self._client = client or httpx.Client(timeout=timeout)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._predict(texts, task_type="RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._predict([text], task_type="RETRIEVAL_QUERY")[0]

    def _predict(self, texts: Sequence[str], *, task_type: str) -> list[list[float]]:
        url = (
            f"https://{self.location}-aiplatform.googleapis.com/v1/projects/{self.project_id}/"
            f"locations/{self.location}/publishers/google/models/{self.model}:predict"
        )
        payload = {"instances": [{"content": t, "task_type": task_type} for t in texts]}
        headers = {"Authorization": f"Bearer {self.access_token}"}
        response = self._client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return [[float(x) for x in pred["embeddings"]["values"]] for pred in data["predictions"]]


class AzureOpenAIEmbeddingProvider:
    """Azure OpenAI embedding adapter (REST)."""

    name = "azure_openai"

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        deployment: str,
        api_version: str = "2024-10-21",
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not endpoint or not api_key or not deployment:
            raise ValueError(
                "AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, and "
                "AZURE_OPENAI_EMBEDDING_DEPLOYMENT are required for azure_openai"
            )
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.deployment = deployment
        self.api_version = api_version
        self._client = client or httpx.Client(timeout=timeout)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        url = (
            f"{self.endpoint}/openai/deployments/{self.deployment}/embeddings"
            f"?api-version={self.api_version}"
        )
        headers = {"api-key": self.api_key}
        response = self._client.post(url, json={"input": list(texts)}, headers=headers)
        response.raise_for_status()
        data = response.json()["data"]
        ordered = sorted(data, key=lambda item: int(item["index"]))
        return [[float(x) for x in item["embedding"]] for item in ordered]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    """Instantiate the configured embedding provider."""
    if settings.embedding_provider == "local":
        return LocalSemanticEmbedder()
    if settings.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_embedding_model,
        )
    if settings.embedding_provider == "vertex_ai":
        return VertexAIEmbeddingProvider(
            project_id=settings.vertex_project_id,
            location=settings.vertex_location,
            access_token=settings.vertex_access_token,
            model=settings.vertex_embedding_model,
        )
    if settings.embedding_provider == "azure_openai":
        return AzureOpenAIEmbeddingProvider(
            endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            deployment=settings.azure_openai_embedding_deployment,
            api_version=settings.azure_openai_api_version,
        )
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")
