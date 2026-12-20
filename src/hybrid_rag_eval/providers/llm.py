"""Geradores de resposta com citação obrigatória: modo local determinístico + provedores cloud."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Protocol

import httpx

from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.models import RetrievedChunk
from hybrid_rag_eval.text_utils import (
    INLINE_CODE_RE,
    STOPWORDS,
    TOKEN_RE,
    WORD_TO_CONCEPTS,
    stem_word,
    strip_accents,
)

ABSTENTION_RESPONSE = (
    "EVIDENCIA_INSUFICIENTE: Os documentos recuperados não contêm informações verificadas "
    "suficientes para responder a esta pergunta."
)

GROUNDED_SYSTEM_PROMPT = (
    "Você é um assistente corporativo de precisão. Responda à pergunta usando EXCLUSIVAMENTE "
    "os trechos de contexto recuperados abaixo. TODA frase factual deve terminar com uma ou mais "
    "citações exatas entre colchetes correspondendo a um chunk_id fornecido, ex.: "
    "[contrato_msa_2026::sec::001]. Nunca invente IDs de chunks, números, datas ou cláusulas "
    "que não estejam explicitamente nos trechos. Se o contexto não responder à pergunta, responda "
    f'exatamente: "{ABSTENTION_RESPONSE}"'
)

_SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\bArt)(?<!\bLtda)(?<!\bS\.A)(?<!\bInc)(?<!\bPar)(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9])"
)
_GENERIC_BRAND_TOKENS = frozenset(
    {
        "aurora",
        "lojas",
        "loja",
        "varejo",
        "empresa",
        "plataforma",
        "plano",
        "tier",
        "company",
        "platform",
        "relatorio",
        "documento",
        "politica",
        "manual",
        "regra",
        "regras",
    }
)


class LLMProvider(Protocol):
    """Protocol implemented by local and cloud grounded answer generators."""

    name: str

    def generate_grounded_answer(
        self, question: str, contexts: Sequence[RetrievedChunk]
    ) -> str: ...


def format_context_prompt(question: str, contexts: Sequence[RetrievedChunk]) -> str:
    """Format retrieved chunks into a deterministic numbered prompt block."""
    blocks = []
    for rc in contexts:
        page_info = f" | page={rc.chunk.page_start}" if rc.chunk.page_start else ""
        blocks.append(
            f"[{rc.chunk.chunk_id}] (doc={rc.chunk.doc_id} | "
            f"section={rc.chunk.section_path}{page_info})\n{rc.chunk.text}"
        )
    joined = "\n\n".join(blocks)
    return f"Contexto:\n{joined}\n\nPergunta: {question}\n\nResposta Fundamentada:"


class LocalExtractiveLLM:
    """Deterministic offline generator producing strictly cited sentences or abstention."""

    name = "local"

    def __init__(self, min_confidence: float = 0.30, max_sentences: int = 2) -> None:
        self.min_confidence = min_confidence
        self.max_sentences = max_sentences

    def generate_grounded_answer(
        self, question: str, contexts: Sequence[RetrievedChunk]
    ) -> str:
        if not contexts:
            return ABSTENTION_RESPONSE

        q_codes = {c.upper() for c in INLINE_CODE_RE.findall(question)}
        q_tokens = _content_tokens(question)
        q_concepts = _extract_concepts(q_tokens)

        if q_codes:
            corpus_codes = {
                c.upper() for rc in contexts for c in INLINE_CODE_RE.findall(rc.chunk.text)
            }
            if not (q_codes & corpus_codes):
                return ABSTENTION_RESPONSE

        scored_sentences: list[tuple[float, float, str, str]] = []
        for rank_idx, rc in enumerate(contexts[:4]):
            rank_bonus = 0.05 / (rank_idx + 1)
            sec_code = rc.chunk.metadata.get("section_code")
            if isinstance(sec_code, str) and sec_code:
                chunk_codes = {sec_code.upper()}
            else:
                first_line = rc.chunk.text.splitlines()[0] if rc.chunk.text else ""
                chunk_codes = {c.upper() for c in INLINE_CODE_RE.findall(first_line)}
            chunk_code_overlap = (len(q_codes & chunk_codes) / len(q_codes)) if q_codes else 0.0
            for raw_sentence in _split_chunk_sentences(rc.chunk.text):
                evidence_score = _score_sentence(
                    raw_sentence,
                    q_codes,
                    q_tokens,
                    q_concepts,
                    chunk_code_overlap=chunk_code_overlap,
                )
                if evidence_score > 0.0:
                    scored_sentences.append(
                        (
                            evidence_score + rank_bonus,
                            evidence_score,
                            raw_sentence,
                            rc.chunk.chunk_id,
                        )
                    )

        if not scored_sentences:
            return ABSTENTION_RESPONSE

        scored_sentences.sort(key=lambda item: item[0], reverse=True)
        best_evidence = scored_sentences[0][1]
        if best_evidence < self.min_confidence:
            return ABSTENTION_RESPONSE

        best_selection = scored_sentences[0][0]
        selected: list[str] = []
        seen_sentences: set[str] = set()
        for sel_score, ev_score, sentence, chunk_id in scored_sentences:
            if len(selected) >= self.max_sentences:
                break
            below_relative = sel_score < best_selection * 0.60
            below_floor = ev_score < self.min_confidence * 0.75
            if selected and (below_relative or below_floor):
                continue
            normalized = sentence.strip()
            if normalized in seen_sentences:
                continue
            seen_sentences.add(normalized)
            cleaned = normalized.rstrip()
            if cleaned.endswith((".", "!", "?")):
                cited = f"{cleaned[:-1]} [{chunk_id}]{cleaned[-1]}"
            else:
                cited = f"{cleaned} [{chunk_id}]."
            selected.append(cited)

        if not selected:
            return ABSTENTION_RESPONSE
        return " ".join(selected)


class GeminiLLMProvider:
    """Google Gemini Developer API grounded generation adapter (REST)."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        timeout: float = 45.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        self.api_key = api_key
        self.model = model
        self._client = client or httpx.Client(timeout=timeout)

    def generate_grounded_answer(
        self, question: str, contexts: Sequence[RetrievedChunk]
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": GROUNDED_SYSTEM_PROMPT}]},
            "contents": [
                {"role": "user", "parts": [{"text": format_context_prompt(question, contexts)}]}
            ],
            "generationConfig": {"temperature": 0.0},
        }
        response = self._client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"]).strip()


class VertexAILLMProvider:
    """Google Cloud Vertex AI grounded generation adapter (REST)."""

    name = "vertex_ai"

    def __init__(
        self,
        project_id: str,
        location: str,
        access_token: str,
        model: str = "gemini-2.5-flash",
        timeout: float = 45.0,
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

    def generate_grounded_answer(
        self, question: str, contexts: Sequence[RetrievedChunk]
    ) -> str:
        url = (
            f"https://{self.location}-aiplatform.googleapis.com/v1/projects/{self.project_id}/"
            f"locations/{self.location}/publishers/google/models/{self.model}:generateContent"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": GROUNDED_SYSTEM_PROMPT}]},
            "contents": [
                {"role": "user", "parts": [{"text": format_context_prompt(question, contexts)}]}
            ],
            "generationConfig": {"temperature": 0.0},
        }
        headers = {"Authorization": f"Bearer {self.access_token}"}
        response = self._client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"]).strip()


class AzureOpenAILLMProvider:
    """Azure OpenAI Chat Completions grounded generation adapter (REST)."""

    name = "azure_openai"

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        deployment: str,
        api_version: str = "2024-10-21",
        timeout: float = 45.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not endpoint or not api_key or not deployment:
            raise ValueError(
                "AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, and "
                "AZURE_OPENAI_CHAT_DEPLOYMENT are required for azure_openai"
            )
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.deployment = deployment
        self.api_version = api_version
        self._client = client or httpx.Client(timeout=timeout)

    def generate_grounded_answer(
        self, question: str, contexts: Sequence[RetrievedChunk]
    ) -> str:
        url = (
            f"{self.endpoint}/openai/deployments/{self.deployment}/chat/completions"
            f"?api-version={self.api_version}"
        )
        payload = {
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": GROUNDED_SYSTEM_PROMPT},
                {"role": "user", "content": format_context_prompt(question, contexts)},
            ],
        }
        headers = {"api-key": self.api_key}
        response = self._client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return str(data["choices"][0]["message"]["content"]).strip()


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured grounded LLM provider."""
    if settings.llm_provider == "local":
        return LocalExtractiveLLM(min_confidence=settings.min_retrieval_confidence)
    if settings.llm_provider == "gemini":
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_generation_model,
        )
    if settings.llm_provider == "vertex_ai":
        return VertexAILLMProvider(
            project_id=settings.vertex_project_id,
            location=settings.vertex_location,
            access_token=settings.vertex_access_token,
            model=settings.vertex_generation_model,
        )
    if settings.llm_provider == "azure_openai":
        return AzureOpenAILLMProvider(
            endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            deployment=settings.azure_openai_chat_deployment,
            api_version=settings.azure_openai_api_version,
        )
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


def _content_tokens(text: str) -> set[str]:
    tokens = set()
    for tok in TOKEN_RE.findall(text):
        folded = strip_accents(tok.lower())
        if folded in STOPWORDS or folded in _GENERIC_BRAND_TOKENS or len(folded) < 2:
            continue
        tokens.add(stem_word(folded))
    return tokens


def _extract_concepts(tokens: set[str]) -> set[str]:
    concepts: set[str] = set()
    for tok in tokens:
        for concept in WORD_TO_CONCEPTS.get(tok, ()):
            concepts.add(concept)
    return concepts


def _split_chunk_sentences(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    body_lines = lines[1:] if len(lines) > 1 and not lines[0].endswith(".") else lines
    sentences: list[str] = []
    for line in body_lines:
        # Prefer full prose sentences over isolated short table cell fragments.
        if not line.endswith((".", "!", "?")) and len(line) < 55:
            continue
        for part in _SENTENCE_SPLIT_RE.split(line):
            cleaned = part.strip()
            if len(cleaned) >= 24:
                sentences.append(cleaned)
    return sentences


def _score_sentence(
    sentence: str,
    q_codes: set[str],
    q_tokens: set[str],
    q_concepts: set[str],
    *,
    chunk_code_overlap: float = 0.0,
) -> float:
    s_codes = {c.upper() for c in INLINE_CODE_RE.findall(sentence)}
    s_tokens = _content_tokens(sentence)
    s_concepts = _extract_concepts(s_tokens)

    code_score = 0.0
    if q_codes:
        direct_code = len(q_codes & s_codes) / len(q_codes)
        code_score = max(direct_code, 0.72 * chunk_code_overlap)

    lexical_score = 0.0
    if q_tokens:
        lexical_score = len(q_tokens & s_tokens) / max(1, min(len(q_tokens), 10))

    concept_score = 0.0
    if q_concepts:
        concept_score = len(q_concepts & s_concepts) / len(q_concepts)

    if q_codes:
        return 0.50 * code_score + 0.30 * lexical_score + 0.20 * concept_score

    shared_concepts = q_concepts & s_concepts
    shared_tokens = q_tokens & s_tokens
    if not shared_tokens and len(shared_concepts) < 1:
        return 0.0
    if len(shared_tokens) <= 1 and len(shared_concepts) <= 1 and lexical_score < 0.45:
        return 0.15 * lexical_score + 0.10 * concept_score
    return 0.50 * lexical_score + 0.50 * concept_score
