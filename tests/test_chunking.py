"""Tests for fixed-size and section-aware document chunking."""

from __future__ import annotations

import pytest

from hybrid_rag_eval.chunking import chunk_document, chunk_fixed_size, chunk_section_aware
from hybrid_rag_eval.models import Document

SAMPLE_MD = """# Enterprise Policy

## CL-1.0 Scope
Under clause CL-1.0, internal teams may access the service for authorized operations.

## CL-2.0 Billing
Under clause CL-2.0, invoices are due within 30 calendar days.
Late payments accrue 1.5% monthly interest.
"""


def test_section_aware_preserves_hierarchy_and_codes() -> None:
    doc = Document(doc_id="sample", title="Enterprise Policy", content=SAMPLE_MD)
    chunks = chunk_section_aware(doc, max_chars=500)

    assert len(chunks) == 2
    assert chunks[0].chunk_id == "sample::sec::000"
    assert chunks[0].section_path == "Enterprise Policy > CL-1.0 Scope"
    assert chunks[0].metadata["section_code"] == "CL-1.0"
    assert "CL-1.0" in chunks[0].text

    assert chunks[1].section_path == "Enterprise Policy > CL-2.0 Billing"
    assert chunks[1].metadata["section_code"] == "CL-2.0"
    assert "1.5%" in chunks[1].text


def test_section_aware_splits_long_section_and_keeps_header() -> None:
    long_body = " ".join(
        f"Sentence number {i} describes compliance obligations." for i in range(40)
    )
    doc = Document(
        doc_id="long",
        title="Long Doc",
        content=f"# Long Doc\n\n## SEC-01 Long\n{long_body}",
    )
    chunks = chunk_section_aware(doc, max_chars=300, overlap=40)

    assert len(chunks) >= 3
    for chunk in chunks:
        assert chunk.text.startswith("SEC-01 Long\n")
        assert chunk.metadata["section_code"] == "SEC-01"


def test_fixed_size_sliding_window_and_validation() -> None:
    doc = Document(doc_id="sample", title="Enterprise Policy", content=SAMPLE_MD)
    chunks = chunk_fixed_size(doc, chunk_size=120, overlap=25)

    assert len(chunks) >= 2
    assert all(c.strategy == "fixed_size" for c in chunks)
    assert chunks[0].chunk_id == "sample::fixed::000"

    with pytest.raises(ValueError, match="overlap"):
        chunk_fixed_size(doc, chunk_size=100, overlap=100)


def test_chunk_document_dispatch() -> None:
    doc = Document(doc_id="sample", title="Enterprise Policy", content=SAMPLE_MD)
    sec = chunk_document(doc, strategy="section_aware")
    fix = chunk_document(doc, strategy="fixed_size", fixed_chunk_size=140, fixed_chunk_overlap=20)
    assert sec[0].strategy == "section_aware"
    assert fix[0].strategy == "fixed_size"
