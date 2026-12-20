"""Offline evaluation harness comparing chunking strategies x retrieval modes + citation guard."""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.corpus import load_corpus_dir
from hybrid_rag_eval.models import Chunk, ChunkingStrategy, RetrievalMode, RetrievedChunk
from hybrid_rag_eval.pipeline import RAGPipeline
from hybrid_rag_eval.store import SQLiteHybridStore
from hybrid_rag_eval.verifier import verify_citations


@dataclass(frozen=True)
class EvalItem:
    item_id: str
    category: str
    answerable: bool
    question: str
    expected_doc_id: str | None
    required_phrases: tuple[str, ...]


def load_eval_dataset(path: Path) -> list[EvalItem]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        EvalItem(
            item_id=row["id"],
            category=row["category"],
            answerable=bool(row["answerable"]),
            question=row["question"],
            expected_doc_id=row.get("expected_doc_id"),
            required_phrases=tuple(row.get("required_phrases", [])),
        )
        for row in raw
    ]


def is_chunk_relevant(chunk: Chunk, item: EvalItem) -> bool:
    """A chunk is relevant if it comes from the target doc and contains all required evidence."""
    if not item.answerable or not item.expected_doc_id:
        return False
    if chunk.doc_id != item.expected_doc_id:
        return False
    haystack = f"{chunk.section_path}\n{chunk.text}".lower()
    return all(phrase.lower() in haystack for phrase in item.required_phrases)


def run_unsupported_guard_audit() -> dict[str, Any]:
    """Deterministic adversarial suite verifying unsupported-claim & fabricated-citation blocks."""
    reference_chunk = RetrievedChunk(
        chunk=Chunk(
            chunk_id="msa_enterprise_2026::sec::001",
            doc_id="msa_enterprise_2026",
            doc_title="Enterprise Master Services Agreement (MSA-2026)",
            section_path="MSA-2026 > CL-4.2 Payment Terms",
            text=(
                "Under clause CL-4.2, all undisputed invoices are payable within 30 calendar days "
                "from the invoice issue date (Net 30). Overdue balances accrue interest at 1.5% "
                "per month."
            ),
            strategy="section_aware",
            order_index=1,
        ),
        score=0.95,
    )

    adversarial_cases = [
        (
            "missing_citation",
            "Undisputed invoices are payable within 30 calendar days.",
        ),
        (
            "fabricated_chunk_id",
            (
                "Undisputed invoices are payable within 30 calendar days "
                "[msa_enterprise_2026::sec::999]."
            ),
        ),
        (
            "hallucinated_percentage",
            "Overdue balances accrue interest at 5.0% per month [msa_enterprise_2026::sec::001].",
        ),
        (
            "hallucinated_day_count",
            (
                "Undisputed invoices are payable within 60 calendar days "
                "[msa_enterprise_2026::sec::001]."
            ),
        ),
        (
            "hallucinated_clause_code",
            (
                "Under clause CL-8.9, invoices are due in 30 calendar days "
                "[msa_enterprise_2026::sec::001]."
            ),
        ),
        (
            "unrelated_claim_with_real_citation",
            (
                "Northstar operates five regional warehouses in Germany "
                "[msa_enterprise_2026::sec::001]."
            ),
        ),
    ]

    detected = 0
    details = []
    for name, fake_answer in adversarial_cases:
        report = verify_citations(fake_answer, [reference_chunk])
        blocked = not report.passed
        if blocked:
            detected += 1
        details.append({"case": name, "blocked": blocked, "support": report.mean_support_score})

    total = len(adversarial_cases)
    return {
        "total_cases": total,
        "detected": detected,
        "detection_rate": round(detected / total, 4) if total else 0.0,
        "details": details,
    }


def evaluate_configuration(
    *,
    corpus_dir: Path,
    dataset: list[EvalItem],
    strategy: ChunkingStrategy,
    mode: RetrievalMode,
    top_k: int = 5,
) -> dict[str, Any]:
    """Run one (chunking_strategy, retrieval_mode) pair across the full eval dataset."""
    settings = Settings(
        rag_db_path=":memory:",
        rag_chunking_strategy=strategy,
        rag_default_retrieval_mode=mode,
    )
    store = SQLiteHybridStore(":memory:")
    pipeline = RAGPipeline(settings=settings, store=store)
    try:
        docs = load_corpus_dir(corpus_dir)
        _, chunks_count = pipeline.ingest_documents(docs, strategy=strategy, reset=True)

        answerable_items = [it for it in dataset if it.answerable]
        unanswerable_items = [it for it in dataset if not it.answerable]

        recall3_hits = 0
        recall5_hits = 0
        mrr_sum = 0.0
        valid_citation_hits = 0
        answerable_non_abstain = 0
        latencies_ms: list[float] = []

        by_category: dict[str, dict[str, float]] = {}
        for cat in ("exact_code", "semantic_paraphrase", "hybrid"):
            by_category[cat] = {"count": 0, "r3": 0, "r5": 0, "mrr": 0.0}

        for item in answerable_items:
            result = pipeline.query(item.question, mode=mode, top_k=top_k)
            latencies_ms.append(result.latency_ms)

            first_relevant_rank: int | None = None
            for idx, rc in enumerate(result.retrieved, start=1):
                if is_chunk_relevant(rc.chunk, item):
                    first_relevant_rank = idx
                    break

            cat_bucket = by_category[item.category]
            cat_bucket["count"] += 1
            if first_relevant_rank is not None:
                if first_relevant_rank <= 3:
                    recall3_hits += 1
                    cat_bucket["r3"] += 1
                if first_relevant_rank <= 5:
                    recall5_hits += 1
                    cat_bucket["r5"] += 1
                rr = 1.0 / first_relevant_rank
                mrr_sum += rr
                cat_bucket["mrr"] += rr

            if not result.abstained:
                answerable_non_abstain += 1
                if result.verification.passed:
                    valid_citation_hits += 1

        abstain_correct = 0
        for item in unanswerable_items:
            result = pipeline.query(item.question, mode=mode, top_k=top_k)
            latencies_ms.append(result.latency_ms)
            if result.abstained:
                abstain_correct += 1

        n_ans = len(answerable_items)
        n_unans = len(unanswerable_items)
        category_metrics = {
            cat: {
                "recall_at_3": round(vals["r3"] / vals["count"], 4) if vals["count"] else 0.0,
                "recall_at_5": round(vals["r5"] / vals["count"], 4) if vals["count"] else 0.0,
                "mrr": round(vals["mrr"] / vals["count"], 4) if vals["count"] else 0.0,
            }
            for cat, vals in by_category.items()
        }

        return {
            "strategy": strategy,
            "mode": mode,
            "chunks_indexed": chunks_count,
            "recall_at_3": round(recall3_hits / n_ans, 4) if n_ans else 0.0,
            "recall_at_5": round(recall5_hits / n_ans, 4) if n_ans else 0.0,
            "mrr": round(mrr_sum / n_ans, 4) if n_ans else 0.0,
            "valid_citation_rate": (
                round(valid_citation_hits / answerable_non_abstain, 4)
                if answerable_non_abstain
                else 0.0
            ),
            "answerable_coverage": round(answerable_non_abstain / n_ans, 4) if n_ans else 0.0,
            "abstention_accuracy": round(abstain_correct / n_unans, 4) if n_unans else 0.0,
            "avg_latency_ms": round(statistics.fmean(latencies_ms), 2) if latencies_ms else 0.0,
            "by_category": category_metrics,
        }
    finally:
        pipeline.close()


def render_markdown_report(
    matrix: list[dict[str, Any]],
    guard_audit: dict[str, Any],
    dataset_size: int,
    answerable_size: int,
    unanswerable_size: int,
) -> str:
    """Format benchmark results into a clean GitHub-flavored Markdown report."""
    lines = [
        "# Offline Evaluation Report (`hybrid-rag-eval`)",
        "",
        (
            f"- **Dataset:** {dataset_size} queries "
            f"({answerable_size} answerable: 10 exact-code, 10 semantic paraphrase, 6 hybrid; "
            f"{unanswerable_size} unanswerable out-of-scope)"
        ),
        (
            f"- **Unsupported-Answer Guard Audit:** "
            f"{guard_audit['detected']}/{guard_audit['total_cases']} "
            f"({guard_audit['detection_rate']:.1%}) adversarial unsupported/hallucinated "
            "answers blocked deterministically."
        ),
        "",
        "## Overall Retrieval & Grounding Matrix",
        "",
        (
            "| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | "
            "Valid Citation | Abstention Acc. | Avg Latency |"
        ),
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in matrix:
        lines.append(
            f"| `{row['strategy']}` | `{row['mode']}` | {row['chunks_indexed']} | "
            f"{row['recall_at_3']:.1%} | {row['recall_at_5']:.1%} | {row['mrr']:.3f} | "
            f"{row['valid_citation_rate']:.1%} | {row['abstention_accuracy']:.1%} | "
            f"{row['avg_latency_ms']:.2f} ms |"
        )

    lines.extend(
        [
            "",
            "## Breakdown by Query Type (`section_aware`)",
            "",
            (
                "| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | "
                "Semantic MRR | Hybrid R@3 | Hybrid MRR |"
            ),
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in matrix:
        if row["strategy"] != "section_aware":
            continue
        ec = row["by_category"]["exact_code"]
        sp = row["by_category"]["semantic_paraphrase"]
        hy = row["by_category"]["hybrid"]
        lines.append(
            f"| `{row['mode']}` | {ec['recall_at_3']:.1%} | {ec['mrr']:.3f} | "
            f"{sp['recall_at_3']:.1%} | {sp['mrr']:.3f} | "
            f"{hy['recall_at_3']:.1%} | {hy['mrr']:.3f} |"
        )

    lines.append("")
    return "\n".join(lines)


def run_benchmark_and_save(
    *,
    corpus_dir: Path = Path("data/corpus"),
    dataset_path: Path = Path("eval/dataset.json"),
    output_md: Path | None = Path("eval/report.md"),
    output_json: Path | None = Path("eval/report.json"),
    top_k: int = 5,
) -> dict[str, Any]:
    """Execute the full evaluation matrix and persist Markdown + JSON artifacts."""
    dataset = load_eval_dataset(dataset_path)
    strategies: tuple[ChunkingStrategy, ...] = ("fixed_size", "section_aware")
    modes: tuple[RetrievalMode, ...] = ("bm25", "vector", "hybrid")

    matrix: list[dict[str, Any]] = []
    for strategy in strategies:
        for mode in modes:
            matrix.append(
                evaluate_configuration(
                    corpus_dir=corpus_dir,
                    dataset=dataset,
                    strategy=strategy,
                    mode=mode,
                    top_k=top_k,
                )
            )

    guard_audit = run_unsupported_guard_audit()
    answerable_size = sum(1 for item in dataset if item.answerable)
    unanswerable_size = len(dataset) - answerable_size
    markdown = render_markdown_report(
        matrix=matrix,
        guard_audit=guard_audit,
        dataset_size=len(dataset),
        answerable_size=answerable_size,
        unanswerable_size=unanswerable_size,
    )

    payload = {
        "dataset_size": len(dataset),
        "answerable_size": answerable_size,
        "unanswerable_size": unanswerable_size,
        "matrix": matrix,
        "guard_audit": guard_audit,
        "markdown": markdown,
    }

    if output_md is not None:
        output_md.parent.mkdir(parents=True, exist_ok=True)
        output_md.write_text(markdown, encoding="utf-8")
    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(
            json.dumps({k: v for k, v in payload.items() if k != "markdown"}, indent=2),
            encoding="utf-8",
        )

    return payload
