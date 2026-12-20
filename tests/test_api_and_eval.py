"""Integration tests for FastAPI endpoints, CLI commands, and offline evaluation."""

from __future__ import annotations

import json
from pathlib import Path

from eval.benchmark import run_benchmark_and_save
from fastapi.testclient import TestClient

from hybrid_rag_eval.api import create_app
from hybrid_rag_eval.cli import main as cli_main
from hybrid_rag_eval.config import Settings
from hybrid_rag_eval.corpus import load_corpus_dir
from hybrid_rag_eval.pipeline import RAGPipeline
from hybrid_rag_eval.store import SQLiteHybridStore

REPO_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = REPO_ROOT / "data" / "corpus"
DATASET_PATH = REPO_ROOT / "eval" / "dataset.json"


def test_fastapi_ingest_query_and_health() -> None:
    settings = Settings(rag_db_path=":memory:")
    pipeline = RAGPipeline(settings=settings, store=SQLiteHybridStore(":memory:"))
    app = create_app(settings=settings, pipeline=pipeline)

    with TestClient(app) as client:
        health_before = client.get("/health")
        assert health_before.status_code == 200
        assert health_before.json()["chunks_indexed"] == 0

        # Querying empty index returns 400
        empty_query = client.post("/query", json={"question": "O que determina a CL-4.2?"})
        assert empty_query.status_code == 400

        # Upload a real PDF via POST /ingest/pdf
        pdf_path = CORPUS_DIR / "contrato_msa_2026.pdf"
        with pdf_path.open("rb") as fh:
            pdf_resp = client.post(
                "/ingest/pdf",
                files={"file": (pdf_path.name, fh, "application/pdf")},
                data={"strategy": "section_aware", "reset": "true"},
            )
        assert pdf_resp.status_code == 200
        assert pdf_resp.json()["documents_ingested"] == 1
        assert pdf_resp.json()["chunks_indexed"] >= 5

        docs = [d.model_dump() for d in load_corpus_dir(CORPUS_DIR)]
        ingest_resp = client.post(
            "/ingest",
            json={"documents": docs, "strategy": "section_aware", "reset": True},
        )
        assert ingest_resp.status_code == 200
        body = ingest_resp.json()
        assert body["documents_ingested"] == 12
        assert body["chunks_indexed"] >= 45

        # Grounded hybrid query in Portuguese with PDF page citation
        q_resp = client.post(
            "/query",
            json={
                "question": "O que a CL-4.2 estabelece sobre juros e multa por atraso?",
                "mode": "hybrid",
            },
        )
        assert q_resp.status_code == 200
        q_data = q_resp.json()
        assert q_data["abstained"] is False
        assert q_data["verification"]["passed"] is True
        assert q_data["citations"]
        assert q_data["citations"][0]["page_start"] == 1
        assert "1,5%" in q_data["answer"]

        # Unanswerable query abstains cleanly
        unans_resp = client.post(
            "/query",
            json={
                "question": "O que diz a cláusula CL-99.8 sobre pagamentos em criptomoedas?",
                "mode": "hybrid",
            },
        )
        assert unans_resp.status_code == 200
        assert unans_resp.json()["abstained"] is True
        assert unans_resp.json()["verification"]["passed"] is True

    pipeline.close()


def test_cli_ingest_and_query(tmp_path: Path, capsys: object) -> None:
    db_file = tmp_path / "cli_test.sqlite3"
    rc_ingest = cli_main(
        [
            "ingest",
            "--corpus",
            str(CORPUS_DIR),
            "--strategy",
            "section_aware",
            "--db",
            str(db_file),
            "--reset",
        ]
    )
    assert rc_ingest == 0

    rc_query = cli_main(
        [
            "query",
            "Como corrigir o erro ERR-4092?",
            "--mode",
            "hybrid",
            "--db",
            str(db_file),
            "--json",
        ]
    )
    assert rc_query == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    # Last printed JSON object comes from query command
    json_start = captured.out.find("{")
    parsed = json.loads(captured.out[json_start:])
    assert parsed["verification"]["passed"] is True
    assert "UUIDv4" in parsed["answer"]


def test_offline_benchmark_quality_gates(tmp_path: Path) -> None:
    report = run_benchmark_and_save(
        corpus_dir=CORPUS_DIR,
        dataset_path=DATASET_PATH,
        output_md=tmp_path / "report.md",
        output_json=tmp_path / "report.json",
    )

    by_key = {(r["strategy"], r["mode"]): r for r in report["matrix"]}
    sec_hybrid = by_key[("section_aware", "hybrid")]
    sec_bm25 = by_key[("section_aware", "bm25")]
    sec_vector = by_key[("section_aware", "vector")]

    # Hybrid RRF + section-aware must achieve strong retrieval and outperform naive single modes.
    assert sec_hybrid["recall_at_3"] >= 0.90
    assert sec_hybrid["recall_at_5"] >= 0.95
    assert sec_hybrid["mrr"] >= sec_bm25["mrr"]
    assert sec_hybrid["mrr"] >= sec_vector["mrr"]
    assert sec_hybrid["valid_citation_rate"] == 1.0
    assert sec_hybrid["abstention_accuracy"] >= 0.80
    assert report["guard_audit"]["detection_rate"] == 1.0
