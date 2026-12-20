"""Comparable chunking strategies: fixed-size sliding window vs section-aware markdown."""

from __future__ import annotations

import re

from hybrid_rag_eval.models import Chunk, ChunkingStrategy, Document

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_CODE_PREFIX_RE = re.compile(r"^([A-Z]{2,5}-[A-Z0-9.]+)\b")


def chunk_document(
    document: Document,
    strategy: ChunkingStrategy = "section_aware",
    *,
    fixed_chunk_size: int = 420,
    fixed_chunk_overlap: int = 60,
    section_max_chars: int = 900,
) -> list[Chunk]:
    """Split a document into indexed chunks using the requested strategy."""
    if strategy == "fixed_size":
        return chunk_fixed_size(
            document,
            chunk_size=fixed_chunk_size,
            overlap=fixed_chunk_overlap,
        )
    if strategy == "section_aware":
        return chunk_section_aware(
            document,
            max_chars=section_max_chars,
            overlap=min(80, section_max_chars // 6),
        )
    raise ValueError(f"Unsupported chunking strategy: {strategy}")


def chunk_fixed_size(
    document: Document,
    *,
    chunk_size: int = 420,
    overlap: int = 60,
) -> list[Chunk]:
    """Fixed-size character sliding window ignoring heading boundaries.

    Snaps boundaries to nearby whitespace where possible to avoid splitting words mid-token.
    """
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    text = re.sub(r"\s+", " ", document.content).strip()
    if not text:
        return []

    chunks: list[Chunk] = []
    start = 0
    order_index = 0
    total_len = len(text)

    while start < total_len:
        raw_end = min(start + chunk_size, total_len)
        end = raw_end
        if raw_end < total_len:
            # Prefer breaking on whitespace within the final 15% of the window.
            snap_floor = start + int(chunk_size * 0.85)
            ws_pos = text.rfind(" ", snap_floor, raw_end)
            if ws_pos > start:
                end = ws_pos

        segment = text[start:end].strip()
        if segment:
            chunks.append(
                Chunk(
                    chunk_id=f"{document.doc_id}::fixed::{order_index:03d}",
                    doc_id=document.doc_id,
                    doc_title=document.title,
                    section_path=f"{document.title} (window {order_index})",
                    text=segment,
                    strategy="fixed_size",
                    order_index=order_index,
                    metadata={**document.metadata, "char_start": start, "char_end": end},
                )
            )
            order_index += 1

        if end >= total_len:
            break
        start = max(end - overlap, start + 1)

    return chunks


def chunk_section_aware(
    document: Document,
    *,
    max_chars: int = 900,
    overlap: int = 80,
) -> list[Chunk]:
    """Split markdown documents along heading boundaries while preserving hierarchy context."""
    lines = document.content.splitlines()
    heading_stack: list[tuple[int, str]] = []
    current_lines: list[str] = []
    sections: list[tuple[str, str, str | None]] = []

    def flush_section() -> None:
        body = "\n".join(current_lines).strip()
        if not body:
            return
        if heading_stack:
            path = " > ".join(title for _, title in heading_stack)
            leaf_heading = heading_stack[-1][1]
        else:
            path = document.title
            leaf_heading = document.title
        code_match = _CODE_PREFIX_RE.match(leaf_heading)
        section_code = code_match.group(1) if code_match else None
        full_text = f"{leaf_heading}\n{body}" if leaf_heading not in body else body
        sections.append((path, full_text, section_code))

    for line in lines:
        match = _HEADING_RE.match(line.strip())
        if match:
            flush_section()
            current_lines = []
            level = len(match.group(1))
            title = match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
        else:
            current_lines.append(line)

    flush_section()

    # Fallback if the document had headings only or plain text without headings
    if not sections and document.content.strip():
        sections.append((document.title, document.content.strip(), None))

    chunks: list[Chunk] = []
    order_index = 0
    for section_path, section_text, section_code in sections:
        parts = _split_long_section(section_text, max_chars=max_chars, overlap=overlap)
        for part_idx, part_text in enumerate(parts):
            metadata = {**document.metadata, "section_part": part_idx}
            if section_code:
                metadata["section_code"] = section_code
            chunks.append(
                Chunk(
                    chunk_id=f"{document.doc_id}::sec::{order_index:03d}",
                    doc_id=document.doc_id,
                    doc_title=document.title,
                    section_path=section_path,
                    text=part_text,
                    strategy="section_aware",
                    order_index=order_index,
                    metadata=metadata,
                )
            )
            order_index += 1

    return chunks


def _split_long_section(text: str, *, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    lines = text.splitlines()
    header = lines[0] if len(lines) > 1 else ""
    body = "\n".join(lines[1:]).strip() if header else text
    prefix = f"{header}\n" if header else ""
    budget = max(120, max_chars - len(prefix))

    parts: list[str] = []
    start = 0
    while start < len(body):
        raw_end = min(start + budget, len(body))
        end = raw_end
        if raw_end < len(body):
            ws = body.rfind(" ", start + int(budget * 0.8), raw_end)
            if ws > start:
                end = ws
        segment = body[start:end].strip()
        if segment:
            parts.append(f"{prefix}{segment}")
        if end >= len(body):
            break
        start = max(end - overlap, start + 1)

    return parts
