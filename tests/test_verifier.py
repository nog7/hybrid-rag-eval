"""Tests for deterministic sentence-level citation and grounding verification."""

from __future__ import annotations

from hybrid_rag_eval.models import Chunk, RetrievedChunk
from hybrid_rag_eval.providers.llm import ABSTENTION_RESPONSE
from hybrid_rag_eval.verifier import verify_citations


def _sample_context() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk=Chunk(
                chunk_id="msa::sec::001",
                doc_id="msa",
                doc_title="MSA",
                section_path="MSA > CL-4.2",
                text=(
                    "Under clause CL-4.2, undisputed invoices are payable within 30 calendar days. "
                    "Overdue balances accrue interest at 1.5% per month."
                ),
                strategy="section_aware",
                order_index=1,
            ),
            score=0.9,
        )
    ]


def test_valid_cited_answer_passes() -> None:
    answer = (
        "Under clause CL-4.2, undisputed invoices are payable within 30 calendar days "
        "[msa::sec::001]. Overdue balances accrue interest at 1.5% per month [msa::sec::001]."
    )
    report = verify_citations(answer, _sample_context())
    assert report.passed is True
    assert report.abstained is False
    assert report.total_sentences == 2
    assert report.valid_cited_sentences == 2
    assert report.citation_coverage == 1.0
    assert report.invalid_citations == []


def test_missing_citation_fails() -> None:
    answer = "Undisputed invoices are payable within 30 calendar days."
    report = verify_citations(answer, _sample_context())
    assert report.passed is False
    assert report.checks[0].missing_citation is True


def test_fabricated_chunk_id_fails() -> None:
    answer = "Undisputed invoices are payable within 30 calendar days [msa::sec::999]."
    report = verify_citations(answer, _sample_context())
    assert report.passed is False
    assert report.invalid_citations == ["msa::sec::999"]


def test_numeric_hallucination_fails_even_with_valid_citation() -> None:
    answer = "Overdue balances accrue interest at 5.0% per month [msa::sec::001]."
    report = verify_citations(answer, _sample_context())
    assert report.passed is False
    assert report.checks[0].supported is False


def test_clause_code_hallucination_fails() -> None:
    answer = "Under clause CL-9.9, undisputed invoices are payable within 30 days [msa::sec::001]."
    report = verify_citations(answer, _sample_context())
    assert report.passed is False


def test_abstention_passes_cleanly() -> None:
    report = verify_citations(ABSTENTION_RESPONSE, _sample_context())
    assert report.passed is True
    assert report.abstained is True
