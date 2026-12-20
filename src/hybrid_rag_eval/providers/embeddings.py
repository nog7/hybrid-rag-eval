"""Embedding providers: deterministic local semantic proxy + Gemini, Vertex AI, Azure OpenAI."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

import httpx

from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.retrieval import EmbeddingProvider

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-._][A-Za-z0-9]+)*")
_OPAQUE_CODE_RE = re.compile(r"^[A-Z]{2,5}-[A-Z0-9.]+$")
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
        "get",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "must",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "there",
        "these",
        "they",
        "this",
        "to",
        "under",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)

# Shared semantic concept axes for deterministic offline semantic retrieval.
# Captures real synonymy/paraphrase relationships while intentionally NOT memorizing
# opaque clause or error codes (which dense embeddings struggle with in practice).
_CONCEPT_GROUPS: dict[str, tuple[str, ...]] = {
    "concept_refund": (
        "refund",
        "reimbursement",
        "money",
        "back",
        "prepaid",
        "unhappy",
        "return",
        "duplicate",
        "annual",
        "monthly",
        "cancel",
        "cancelled",
        "cancellation",
    ),
    "concept_downgrade": (
        "downgrade",
        "reduce",
        "reduction",
        "seat",
        "seats",
        "prorated",
        "unused",
        "balance",
        "mid-term",
        "credit",
        "credits",
    ),
    "concept_payment_late": (
        "payment",
        "pay",
        "payable",
        "invoice",
        "invoices",
        "overdue",
        "late",
        "delinquency",
        "interest",
        "penalty",
        "suspend",
        "suspension",
        "wire",
        "ach",
        "net",
    ),
    "concept_dispute_billing": (
        "dispute",
        "contest",
        "contesting",
        "wrong",
        "incorrect",
        "charge",
        "line",
        "finance",
        "billing",
    ),
    "concept_tax": (
        "tax",
        "vat",
        "exempt",
        "exemption",
        "certificate",
        "resale",
        "retroactive",
        "sales",
    ),
    "concept_renewal_termination": (
        "renew",
        "renewal",
        "auto-renewal",
        "terminate",
        "termination",
        "exit",
        "leave",
        "stop",
        "contract",
        "notice",
        "cure",
        "breach",
    ),
    "concept_liability": (
        "liability",
        "cap",
        "super-cap",
        "damages",
        "indemnity",
        "negligence",
        "confidentiality",
        "fees",
        "maximum",
    ),
    "concept_law_arbitration": (
        "law",
        "governing",
        "jurisdiction",
        "delaware",
        "arbitration",
        "negotiation",
        "legal",
        "court",
        "sponsors",
    ),
    "concept_uptime_sla": (
        "uptime",
        "availability",
        "sla",
        "downtime",
        "outage",
        "maintenance",
        "sunday",
        "enterprise",
        "growth",
        "credit",
        "percentage",
    ),
    "concept_incident_sev": (
        "incident",
        "outage",
        "severity",
        "critical",
        "degraded",
        "latency",
        "commander",
        "status",
        "rca",
        "root",
        "cause",
        "response",
        "bridge",
    ),
    "concept_escalation_oncall": (
        "escalate",
        "escalation",
        "on-call",
        "pagerduty",
        "acknowledge",
        "unacknowledged",
        "secondary",
        "manager",
        "vp",
    ),
    "concept_disaster_recovery": (
        "disaster",
        "recovery",
        "rto",
        "rpo",
        "failover",
        "backup",
        "backups",
        "snapshot",
        "snapshots",
        "restore",
        "drill",
        "regional",
    ),
    "concept_residency": (
        "residency",
        "region",
        "regions",
        "europe",
        "eu",
        "us",
        "pin",
        "pinning",
        "location",
        "transfer",
        "sovereignty",
        "hosted",
    ),
    "concept_breach_security": (
        "breach",
        "leak",
        "compromise",
        "unauthorized",
        "personal",
        "security",
        "notify",
        "notification",
        "sirt",
        "disclosure",
        "hours",
    ),
    "concept_subprocessor": (
        "subprocessor",
        "subprocessors",
        "vendor",
        "vendors",
        "third-party",
        "object",
        "objection",
        "onboard",
        "onboarding",
    ),
    "concept_encryption_keys": (
        "encrypt",
        "encryption",
        "tls",
        "aes",
        "cmek",
        "kms",
        "vault",
        "key",
        "keys",
        "rotation",
        "rotate",
        "cryptographic",
    ),
    "concept_retention_deletion": (
        "retention",
        "delete",
        "deletion",
        "purge",
        "purged",
        "erase",
        "export",
        "offboarding",
        "leaving",
        "backups",
    ),
    "concept_api_limits": (
        "batch",
        "payload",
        "limit",
        "limits",
        "size",
        "throughput",
        "megabytes",
        "mb",
        "upload",
        "ingest",
        "ingestion",
        "characters",
    ),
    "concept_rate_limit": (
        "rate",
        "quota",
        "throttled",
        "throttling",
        "429",
        "retry",
        "backoff",
        "jitter",
        "requests",
        "minute",
    ),
    "concept_idempotency": (
        "idempotency",
        "idempotent",
        "conflict",
        "409",
        "duplicate",
        "header",
        "uuid",
        "hash",
    ),
    "concept_vector_timeout": (
        "timeout",
        "504",
        "deadline",
        "fallback",
        "degraded",
        "vector",
        "bm25",
        "lexical",
        "slow",
    ),
    "concept_citation_guard": (
        "citation",
        "citations",
        "hallucinated",
        "fabricated",
        "invalid",
        "chunk",
        "grounding",
        "abstention",
        "bracketed",
    ),
    "concept_access_users": (
        "authorized",
        "users",
        "contractor",
        "contractors",
        "audit",
        "provisioning",
        "administrator",
        "license",
        "internal",
    ),
}

_WORD_TO_CONCEPTS: dict[str, list[str]] = {}
for _concept, _terms in _CONCEPT_GROUPS.items():
    for _term in _terms:
        _WORD_TO_CONCEPTS.setdefault(_term, []).append(_concept)


def _stem(word: str) -> str:
    """Lightweight suffix stemmer for English business prose."""
    w = word.lower()
    suffixes = (
        "ations",
        "ation",
        "ments",
        "ment",
        "ings",
        "ing",
        "ies",
        "ied",
        "ed",
        "es",
        "s",
    )
    for suffix in suffixes:
        if len(w) > len(suffix) + 3 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


class LocalSemanticEmbedder:
    """Deterministic, zero-dependency semantic proxy embedder for offline CI & evals.

    Combines semantic concept projections, stemmed word hashes, and character n-grams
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
        raw_tokens = _WORD_RE.findall(text)

        for raw in raw_tokens:
            # Dense embeddings struggle with opaque alphanumeric identifiers like CL-4.2 / ERR-4092.
            if _OPAQUE_CODE_RE.match(raw):
                self._add_feature(vec, f"code:{raw.lower()}", weight=0.12)
                continue

            lower = raw.lower()
            if lower in _STOPWORDS or len(lower) < 2:
                continue

            # Concept projection (strongest semantic signal for paraphrased queries)
            concepts = _WORD_TO_CONCEPTS.get(lower, [])
            if not concepts:
                concepts = _WORD_TO_CONCEPTS.get(_stem(lower), [])
            for concept in concepts:
                self._add_feature(vec, concept, weight=2.4)

            # Stemmed lexical component
            stemmed = _stem(lower)
            self._add_feature(vec, f"stem:{stemmed}", weight=1.0)

            # Character 4-grams for morphological similarity
            if len(lower) >= 4:
                padded = f"^{lower}$"
                for i in range(len(padded) - 3):
                    self._add_feature(vec, f"ng:{padded[i : i + 4]}", weight=0.25)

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
