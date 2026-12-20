"""Carregamento e normalização de documentos PDF, Markdown e texto puro."""

from __future__ import annotations

import io
import re
from pathlib import Path

from pypdf import PdfReader

from hybrid_rag_eval.models import Document

PAGE_MARKER_PREFIX = "[[PAGE:"
PAGE_MARKER_RE = re.compile(r"\[\[PAGE:(\d+)\]\]")

_FOOTER_PAGE_RE = re.compile(r"^P[aá]gina\s+\d+\s+de\s+\d+$", re.IGNORECASE)
_FOOTER_BRAND_RE = re.compile(r"^Vértice Cloud Sistemas Ltda\.\s*·", re.IGNORECASE)
_SECTION_CODE_LINE_RE = re.compile(
    r"^([A-Z]{2,5}-[A-Z0-9]+(?:[.-][A-Z0-9]+)*)\s+[\u2014\u2013-]\s+(.+)$"
)
_RUNNING_DOC_CODE_RE = re.compile(r"^[A-Z]{3}-[A-Z0-9-]+-20\d{2}(?:-[A-Z]{2})?$")


def load_corpus_dir(directory: str | Path) -> list[Document]:
    """Load all .pdf, .md, and .txt files in a directory sorted deterministically by filename."""
    corpus_path = Path(directory)
    if not corpus_path.exists() or not corpus_path.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_path}")

    documents: list[Document] = []
    files = sorted(
        p
        for p in corpus_path.iterdir()
        if p.is_file() and p.suffix.lower() in {".pdf", ".md", ".txt"}
    )
    for file_path in files:
        if file_path.suffix.lower() == ".pdf":
            doc = load_pdf_file(file_path)
            if doc.content.strip():
                documents.append(doc)
        else:
            content = file_path.read_text(encoding="utf-8").strip()
            if not content:
                continue
            title = _extract_markdown_title(
                content, fallback=file_path.stem.replace("_", " ").title()
            )
            documents.append(
                Document(
                    doc_id=file_path.stem,
                    title=title,
                    content=content,
                    source=file_path.name,
                    metadata={"format": file_path.suffix.lstrip(".").lower()},
                )
            )
    return documents


def load_pdf_file(file_path: str | Path) -> Document:
    """Extract cleaned structured text with page markers from a PDF file on disk."""
    path = Path(file_path)
    return load_pdf_bytes(path.read_bytes(), filename=path.name)


def load_pdf_bytes(data: bytes, *, filename: str, doc_id: str | None = None) -> Document:
    """Extract cleaned structured text with page markers from raw PDF bytes."""
    reader = PdfReader(io.BytesIO(data))
    stem = Path(filename).stem
    meta_title = (reader.metadata.title or "").strip() if reader.metadata else ""
    title = meta_title or stem.replace("_", " ").title()

    cleaned_pages: list[str] = []
    for page_num, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = _clean_pdf_page_text(raw_text, doc_title=title)
        if cleaned:
            cleaned_pages.append(f"[[PAGE:{page_num}]]\n{cleaned}")

    full_content = "\n\n".join(cleaned_pages).strip()
    return Document(
        doc_id=doc_id or stem,
        title=title,
        content=full_content,
        source=filename,
        metadata={"format": "pdf", "page_count": len(reader.pages)},
    )


def _clean_pdf_page_text(raw_text: str, *, doc_title: str) -> str:
    """Remove repeating PDF running headers/footers and unwrap mid-sentence line wraps."""
    raw_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    filtered: list[str] = []
    title_prefix = doc_title[:50].lower()

    for line in raw_lines:
        if _FOOTER_PAGE_RE.match(line):
            continue
        if _FOOTER_BRAND_RE.match(line):
            continue
        if _RUNNING_DOC_CODE_RE.match(line):
            continue
        # Running header on pages 2+ repeats the document title at the edge of the page.
        if filtered and line.lower().startswith(title_prefix) and len(line) <= len(doc_title) + 4:
            continue
        filtered.append(line)

    # Reflow wrapped lines inside prose paragraphs while preserving headings and short labels.
    rebuilt: list[str] = []
    for line in filtered:
        if _is_structural_line(line):
            rebuilt.append(line)
            continue

        if (
            rebuilt
            and not _is_structural_line(rebuilt[-1])
            and not rebuilt[-1].endswith((".", "!", "?", ":"))
            and _looks_like_continuation(rebuilt[-1], line)
        ):
            rebuilt[-1] = f"{rebuilt[-1]} {line}"
        else:
            rebuilt.append(line)

    return "\n".join(rebuilt)


def _is_structural_line(line: str) -> bool:
    if line.startswith("#"):
        return True
    if _SECTION_CODE_LINE_RE.match(line):
        return True
    return line.isupper() and len(line) <= 65


def _looks_like_continuation(prev: str, curr: str) -> bool:
    # Keep short table/metadata key-value rows distinct from prose continuations.
    if len(prev) < 42 and ":" in prev:
        return False
    return not (len(prev) < 35 and len(curr) < 35)


def _extract_markdown_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback
