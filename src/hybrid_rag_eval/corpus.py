"""Utilities for loading markdown and plain-text documents from disk."""

from __future__ import annotations

from pathlib import Path

from hybrid_rag_eval.models import Document


def load_corpus_dir(directory: str | Path) -> list[Document]:
    """Load all .md and .txt files in a directory sorted deterministically by filename."""
    corpus_path = Path(directory)
    if not corpus_path.exists() or not corpus_path.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_path}")

    documents: list[Document] = []
    files = sorted(
        p for p in corpus_path.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt"}
    )
    for file_path in files:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            continue
        title = _extract_title(content, fallback=file_path.stem.replace("_", " ").title())
        documents.append(
            Document(
                doc_id=file_path.stem,
                title=title,
                content=content,
                source=str(file_path.name),
            )
        )
    return documents


def _extract_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback
