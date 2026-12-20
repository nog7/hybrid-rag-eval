"""Command-line interface for ingestion, grounded querying, and offline benchmarking."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.corpus import load_corpus_dir
from hybrid_rag_eval.pipeline import RAGPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hybrid-rag-eval",
        description="Hybrid RAG (BM25 + Vector + RRF) with citation verification and evals.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ingest
    p_ingest = sub.add_parser("ingest", help="Ingest a directory of markdown/text documents.")
    p_ingest.add_argument("--corpus", default="data/corpus", help="Path to corpus directory.")
    p_ingest.add_argument(
        "--strategy",
        choices=["section_aware", "fixed_size"],
        default="section_aware",
        help="Chunking strategy.",
    )
    p_ingest.add_argument("--db", default="data/index/rag.sqlite3", help="SQLite index path.")
    p_ingest.add_argument("--reset", action="store_true", help="Reset index before ingesting.")

    # query
    p_query = sub.add_parser("query", help="Run a grounded query against an indexed store.")
    p_query.add_argument("question", help="User question.")
    p_query.add_argument(
        "--mode",
        choices=["bm25", "vector", "hybrid"],
        default="hybrid",
        help="Retrieval mode.",
    )
    p_query.add_argument("--top-k", type=int, default=5, help="Number of chunks to retrieve.")
    p_query.add_argument("--rrf-k", type=int, default=60, help="RRF smoothing constant.")
    p_query.add_argument("--db", default="data/index/rag.sqlite3", help="SQLite index path.")
    p_query.add_argument("--json", action="store_true", dest="as_json", help="Print JSON output.")

    # eval
    p_eval = sub.add_parser("eval", help="Run the offline chunking x retrieval benchmark.")
    p_eval.add_argument("--corpus", default="data/corpus", help="Path to corpus directory.")
    p_eval.add_argument("--dataset", default="eval/dataset.json", help="Path to eval dataset.")
    p_eval.add_argument("--output-md", default="eval/report.md", help="Markdown report path.")
    p_eval.add_argument("--output-json", default="eval/report.json", help="JSON report path.")
    p_eval.add_argument("--top-k", type=int, default=5, help="Retrieval depth K.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ingest":
        settings = Settings(rag_db_path=args.db, rag_chunking_strategy=args.strategy)
        pipeline = RAGPipeline(settings=settings)
        try:
            docs = load_corpus_dir(args.corpus)
            docs_count, chunks_count = pipeline.ingest_documents(
                docs, strategy=args.strategy, reset=args.reset
            )
            print(
                f"Ingested {docs_count} documents into {chunks_count} chunks "
                f"(strategy={args.strategy}, db={args.db})."
            )
        finally:
            pipeline.close()
        return 0

    if args.command == "query":
        settings = Settings(rag_db_path=args.db, rag_default_retrieval_mode=args.mode)
        pipeline = RAGPipeline(settings=settings)
        try:
            result = pipeline.query(
                args.question,
                mode=args.mode,
                top_k=args.top_k,
                rrf_k=args.rrf_k,
            )
            if args.as_json:
                print(result.model_dump_json(indent=2))
            else:
                print(f"Answer ({result.mode}, {result.latency_ms:.2f} ms):")
                print(result.answer)
                print(
                    f"\nVerification: passed={result.verification.passed} "
                    f"abstained={result.abstained} "
                    f"coverage={result.verification.citation_coverage:.0%} "
                    f"support={result.verification.mean_support_score:.2f}"
                )
                if result.citations:
                    print("Citations:")
                    for cit in result.citations:
                        page_tag = f" (p. {cit.page_start})" if cit.page_start else ""
                        print(f"  - [{cit.chunk_id}] {cit.section_path}{page_tag}")
        finally:
            pipeline.close()
        return 0

    if args.command == "eval":
        from hybrid_rag_eval.evaluation import run_benchmark_and_save

        summary = run_benchmark_and_save(
            corpus_dir=Path(args.corpus),
            dataset_path=Path(args.dataset),
            output_md=Path(args.output_md),
            output_json=Path(args.output_json),
            top_k=args.top_k,
        )
        print(summary["markdown"])
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
