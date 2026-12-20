"""Executable entrypoint for the offline chunking x retrieval evaluation benchmark."""

from __future__ import annotations

from hybrid_rag_eval.evaluation import (
    EvalItem,
    evaluate_configuration,
    is_chunk_relevant,
    load_eval_dataset,
    render_markdown_report,
    run_benchmark_and_save,
    run_unsupported_guard_audit,
)

__all__ = [
    "EvalItem",
    "evaluate_configuration",
    "is_chunk_relevant",
    "load_eval_dataset",
    "render_markdown_report",
    "run_benchmark_and_save",
    "run_unsupported_guard_audit",
]

if __name__ == "__main__":
    result = run_benchmark_and_save()
    print(result["markdown"])
