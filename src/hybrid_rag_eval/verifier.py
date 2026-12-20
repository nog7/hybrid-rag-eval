"""Deterministic sentence-level citation and grounding verifier."""

from __future__ import annotations

import re
from collections.abc import Sequence

from hybrid_rag_eval.models import (
    CitationVerification,
    RetrievedChunk,
    SentenceCitationCheck,
)
from hybrid_rag_eval.providers.embeddings import _STOPWORDS, _stem

ABSTENTION_MARKER = "INSUFFICIENT_EVIDENCE"

_CITATION_RE = re.compile(r"\[([^\[\]\s]+)\]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-._][A-Za-z0-9]+)*")
# Numbers, percentages, and explicit codes that must be preserved verbatim when asserted.
_STRICT_FACT_RE = re.compile(r"\b(?:[A-Z]{2,5}-[A-Z0-9.]+|\d+(?:[.,]\d+)?%?)\b")


def verify_citations(
    answer: str,
    retrieved: Sequence[RetrievedChunk],
    *,
    min_support_score: float = 0.22,
) -> CitationVerification:
    """Verify every sentence cites valid retrieved chunks and is lexically grounded."""
    cleaned_answer = answer.strip()
    if not cleaned_answer:
        return CitationVerification(
            passed=False,
            abstained=False,
            total_sentences=0,
            unsupported_sentences=["<empty answer>"],
        )

    if cleaned_answer.upper().startswith(ABSTENTION_MARKER):
        return CitationVerification(
            passed=True,
            abstained=True,
            total_sentences=0,
            citation_coverage=1.0,
            mean_support_score=1.0,
        )

    chunk_map = {rc.chunk.chunk_id: rc.chunk.text for rc in retrieved}
    sentences = split_answer_sentences(cleaned_answer)

    checks: list[SentenceCitationCheck] = []
    invalid_all: list[str] = []
    unsupported_all: list[str] = []
    valid_count = 0
    support_scores: list[float] = []

    for sentence in sentences:
        cited_ids = _CITATION_RE.findall(sentence)
        missing = len(cited_ids) == 0
        invalid_ids = [cid for cid in cited_ids if cid not in chunk_map]
        valid_ids = [cid for cid in cited_ids if cid in chunk_map]

        if valid_ids:
            evidence_text = " ".join(chunk_map[cid] for cid in valid_ids)
            support = compute_sentence_support(sentence, evidence_text)
        else:
            support = 0.0

        supported = (not missing) and (len(invalid_ids) == 0) and (support >= min_support_score)
        if supported:
            valid_count += 1
        else:
            unsupported_all.append(sentence)

        invalid_all.extend(invalid_ids)
        support_scores.append(support)
        checks.append(
            SentenceCitationCheck(
                sentence=sentence,
                cited_chunk_ids=cited_ids,
                missing_citation=missing,
                invalid_chunk_ids=invalid_ids,
                support_score=round(support, 4),
                supported=supported,
            )
        )

    total = len(sentences)
    coverage = (valid_count / total) if total > 0 else 0.0
    mean_support = (sum(support_scores) / total) if total > 0 else 0.0
    passed = total > 0 and valid_count == total and len(invalid_all) == 0

    return CitationVerification(
        passed=passed,
        abstained=False,
        total_sentences=total,
        valid_cited_sentences=valid_count,
        invalid_citations=sorted(set(invalid_all)),
        unsupported_sentences=unsupported_all,
        citation_coverage=round(coverage, 4),
        mean_support_score=round(mean_support, 4),
        checks=checks,
    )


def split_answer_sentences(answer: str) -> list[str]:
    """Split an answer into sentences while keeping inline [chunk_id] tags intact."""
    normalized = re.sub(r"\s+", " ", answer).strip()
    if not normalized:
        return []
    parts = _SENTENCE_SPLIT_RE.split(normalized)
    return [part.strip() for part in parts if part.strip()]


def compute_sentence_support(sentence: str, evidence_text: str) -> float:
    """Measure deterministic lexical + strict-fact grounding of a sentence against evidence."""
    claim = _CITATION_RE.sub("", sentence).strip()
    claim_tokens = _extract_normalized_tokens(claim)
    if not claim_tokens:
        return 0.0

    evidence_tokens = _extract_normalized_tokens(evidence_text)
    overlap = len(claim_tokens & evidence_tokens)
    base_recall = overlap / len(claim_tokens)

    # Guard against numerical / code hallucinations (e.g., asserting "90 days" when text says "30").
    claim_facts = {m.lower() for m in _STRICT_FACT_RE.findall(claim)}
    if claim_facts:
        evidence_lower = evidence_text.lower()
        evidence_facts = {m.lower() for m in _STRICT_FACT_RE.findall(evidence_text)}
        missing_facts = [
            fact
            for fact in claim_facts
            if fact not in evidence_facts and fact not in evidence_lower
        ]
        if missing_facts:
            # Penalize heavily when explicit numbers or clause codes are not in the cited chunk.
            fact_ratio = (len(claim_facts) - len(missing_facts)) / len(claim_facts)
            return base_recall * fact_ratio * 0.25

    return min(1.0, base_recall)


def _extract_normalized_tokens(text: str) -> set[str]:
    result: set[str] = set()
    for token in _TOKEN_RE.findall(text):
        lower = token.lower()
        if lower in _STOPWORDS or len(lower) < 2:
            continue
        result.add(_stem(lower))
    return result
