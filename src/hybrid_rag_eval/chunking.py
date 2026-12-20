"""Estratégias comparáveis de chunking: janela fixa vs sensível a seções (Markdown e PDF)."""

from __future__ import annotations

import re

from hybrid_rag_eval.corpus import PAGE_MARKER_RE
from hybrid_rag_eval.models import Chunk, ChunkingStrategy, Document

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_PDF_SECTION_RE = re.compile(
    r"^([A-Z]{2,5}-[A-Z0-9]+(?:[.-][A-Z0-9]+)*)\s+[\u2014\u2013-]\s+(.+?)\s*$"
)
_CODE_PREFIX_RE = re.compile(r"^([A-Z]{2,5}-[A-Z0-9]+(?:[.-][A-Z0-9]+)*)\b")


def chunk_document(
    document: Document,
    strategy: ChunkingStrategy = "section_aware",
    *,
    fixed_chunk_size: int = 420,
    fixed_chunk_overlap: int = 60,
    section_max_chars: int = 1400,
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
            overlap=min(90, section_max_chars // 8),
        )
    raise ValueError(f"Unsupported chunking strategy: {strategy}")


def chunk_fixed_size(
    document: Document,
    *,
    chunk_size: int = 420,
    overlap: int = 60,
) -> list[Chunk]:
    """Fixed-size character sliding window ignoring heading boundaries (tracks PDF pages)."""
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    clean_text, page_spans = _extract_text_and_page_spans(document.content)
    text = re.sub(r"\s+", " ", clean_text).strip()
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
            snap_floor = start + int(chunk_size * 0.85)
            ws_pos = text.rfind(" ", snap_floor, raw_end)
            if ws_pos > start:
                end = ws_pos

        segment = text[start:end].strip()
        if segment:
            p_start, p_end = _pages_for_span(start, end, page_spans)
            chunks.append(
                Chunk(
                    chunk_id=f"{document.doc_id}::fixed::{order_index:03d}",
                    doc_id=document.doc_id,
                    doc_title=document.title,
                    section_path=f"{document.title} (janela {order_index})",
                    text=segment,
                    strategy="fixed_size",
                    order_index=order_index,
                    page_start=p_start,
                    page_end=p_end,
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
    max_chars: int = 1400,
    overlap: int = 90,
) -> list[Chunk]:
    """Split Markdown or structured PDF documents along clause/section headings."""
    lines = document.content.splitlines()
    heading_stack: list[tuple[int, str]] = []
    current_lines: list[str] = []
    current_pages: set[int] = set()
    active_page: int | None = None
    sections: list[tuple[str, str, str | None, int | None, int | None]] = []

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
        p_start = min(current_pages) if current_pages else None
        p_end = max(current_pages) if current_pages else None
        sections.append((path, full_text, section_code, p_start, p_end))

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue

        page_match = PAGE_MARKER_RE.fullmatch(stripped)
        if page_match:
            active_page = int(page_match.group(1))
            continue

        md_match = _MD_HEADING_RE.match(stripped)
        if md_match:
            flush_section()
            current_lines = []
            current_pages = {active_page} if active_page is not None else set()
            level = len(md_match.group(1))
            title = md_match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            continue

        pdf_sec_match = _PDF_SECTION_RE.match(stripped)
        if pdf_sec_match:
            flush_section()
            current_lines = []
            current_pages = {active_page} if active_page is not None else set()
            # Keep document title at level 1 and clause/policy section at level 2.
            heading_stack = [(1, document.title), (2, stripped)]
            continue

        current_lines.append(stripped)
        if active_page is not None:
            current_pages.add(active_page)

    flush_section()

    if not sections and document.content.strip():
        clean_fallback = PAGE_MARKER_RE.sub("", document.content).strip()
        sections.append((document.title, clean_fallback, None, active_page, active_page))

    chunks: list[Chunk] = []
    order_index = 0
    for section_path, section_text, section_code, p_start, p_end in sections:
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
                    page_start=p_start,
                    page_end=p_end,
                    metadata=metadata,
                )
            )
            order_index += 1

    return chunks


def _extract_text_and_page_spans(content: str) -> tuple[str, list[tuple[int, int, int]]]:
    """Strip [[PAGE:N]] markers and record normalized char spans per page."""
    matches = list(PAGE_MARKER_RE.finditer(content))
    if not matches:
        return content, []

    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    cursor = 0
    for idx, match in enumerate(matches):
        page_num = int(match.group(1))
        seg_start = match.end()
        seg_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
        normalized = re.sub(r"\s+", " ", content[seg_start:seg_end]).strip()
        if not normalized:
            continue
        if parts:
            cursor += 1  # separating space
        start_pos = cursor
        parts.append(normalized)
        cursor += len(normalized)
        spans.append((start_pos, cursor, page_num))

    return " ".join(parts), spans


def _pages_for_span(
    start: int, end: int, page_spans: list[tuple[int, int, int]]
) -> tuple[int | None, int | None]:
    if not page_spans:
        return None, None
    pages = [page for p_start, p_end, page in page_spans if p_end > start and p_start < end]
    if not pages:
        return None, None
    return min(pages), max(pages)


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
