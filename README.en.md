[Português](README.md) | **English**

# hybrid-rag-eval

Hybrid Retrieval-Augmented Generation over enterprise PDFs (**SQLite FTS5 BM25 + dense vector search + query-adaptive Reciprocal Rank Fusion**) with PDF page provenance, deterministic sentence-level citation verification, and an offline evaluation harness.

## Problem & Why Naive RAG Fails

1. **Dense-only retrieval drops exact identifiers:** pure vector search struggles with opaque clause numbers (`CL-4.2`), policy IDs (`POL-REF-07`), SLA tiers (`SLA-T1`), and API error codes (`ERR-4092`).
2. **Fixed-size chunking breaks PDF clauses and tables:** character sliding windows mix running headers/footers and split clause codes from their numerical deadlines and thresholds.
3. **Unverified generation leaks hallucinations:** without deterministic post-generation citation checking, LLMs fabricate chunk IDs, alter percentages/day counts, or answer out-of-scope questions instead of abstaining.

## Architecture

```mermaid
flowchart LR
    Docs["Portuguese PDF Corpus<br/>5 styled enterprise documents"] --> PDF["PDF Extractor (pypdf)<br/>Header/footer cleanup + page map"]
    PDF --> Chunk["Chunking<br/>fixed_size vs section_aware"]
    Chunk --> FTS["SQLite FTS5<br/>BM25 + remove_diacritics"]
    Chunk --> Vec["SQLite Float32<br/>Cosine Vector Index"]

    Query["User Query"] --> FTS
    Query --> Emb["Embedding Provider<br/>local / Gemini / Vertex AI / Azure OpenAI"]
    Emb --> Vec

    FTS --> RRF["Query-Adaptive<br/>Reciprocal Rank Fusion (RRF)"]
    Vec --> RRF
    RRF --> Gen["Grounded Generator<br/>Mandatory [chunk_id] per sentence"]
    Gen --> Ver["Citation & Fact Verifier<br/>Valid IDs + lexical/numeric guard"]
    Ver --> API["FastAPI (/ingest/pdf, /query) & CLI<br/>Answer + Page Citations + Audit"]

    Eval["Offline Eval Suite (eval/)<br/>32 PT-BR queries + 6 adversarial checks"] -.-> RRF
    Eval -.-> Ver
```

## Styled Enterprise PDF Corpus (PT-BR)

The repository ships 5 multi-page styled corporate PDFs in `data/corpus/` (reproducibly built with `scripts/generate_corpus_pdfs.py`, complete with executive headers, styled tables, callout boxes, and numbered footers):

- `contrato_msa_2026.pdf` — SaaS Master Services Agreement (`CL-2.1`, `CL-4.2`, `CL-7.3`, `CL-9.4`, `CL-11.1`)
- `politica_reembolso_cobranca.pdf` — Refund, SLA Credits & Billing Policy (`POL-REF-07`, `POL-REF-12`, `POL-CRD-14`, `POL-INV-03`, `POL-TAX-09`)
- `runbook_sla_incidentes.pdf` — Production SLA, Severity & On-Call Runbook (`SLA-T1`, `SLA-T2`, `SEV-1`, `SEV-2`, `RUN-ESC-04`, `RUN-DR-08`)
- `adendo_lgpd_seguranca.pdf` — LGPD/DPA Data Protection & Security Addendum (`DPA-3.2`, `DPA-5.1`, `DPA-6.4`, `SEC-KEY-02`, `SEC-RET-09`)
- `manual_operacoes_api.pdf` — API Operations Manual & Error Catalog (`LIM-BATCH-500`, `ERR-2041`, `ERR-4092`, `ERR-4290`, `ERR-5108`)

## Evaluation Results

Measured locally via `python -m eval.benchmark` directly over the 5 Portuguese PDFs and 32-query reference set (`eval/dataset.json`: 10 exact-code, 10 semantic paraphrase, 6 hybrid, and 6 unanswerable out-of-scope queries), plus 6 adversarial hallucination checks.

### Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 45 | 53.8% | 57.7% | 0.444 | 100.0% | 100.0% | 1.49 ms |
| `fixed_size` | `vector` | 45 | 46.2% | 50.0% | 0.411 | 100.0% | 100.0% | 2.44 ms |
| `fixed_size` | `hybrid` | 45 | 53.8% | 61.5% | 0.498 | 100.0% | 100.0% | 3.19 ms |
| `section_aware` | `bm25` | 31 | 92.3% | 92.3% | 0.904 | 100.0% | 100.0% | 1.57 ms |
| `section_aware` | `vector` | 31 | 73.1% | 73.1% | 0.667 | 100.0% | 100.0% | 2.13 ms |
| **`section_aware`** | **`hybrid`** | **31** | **96.2%** | **96.2%** | **0.936** | **100.0%** | **100.0%** | **2.98 ms** |

### Query-Type Breakdown (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 80.0% | 0.750 | 100.0% | 1.000 |
| `vector` | 30.0% | 0.183 | 100.0% | 1.000 | 100.0% | 0.917 |
| **`hybrid`** | **100.0%** | **1.000** | **90.0%** | **0.833** | **100.0%** | **1.000** |

### Unsupported-Answer Guard Audit

Deterministic verification (`src/hybrid_rag_eval/verifier.py`) blocked **6/6 (100.0%)** adversarial cases:

- Missing citation on a factual sentence
- Fabricated chunk ID not present in retrieved context (`ERR-2041` class)
- Altered percentage (`5,0%` vs `1,5%`) attached to a real chunk ID
- Altered day count (`60 dias corridos` vs `30 dias corridos`) attached to a real chunk ID
- Wrong clause reference (`CL-8.9` vs `CL-4.2`) attached to a real chunk ID
- Unrelated claim attached to a real chunk ID

## Key Engineering Decisions & Trade-offs

- **PDF extraction with page provenance and chrome stripping:** `pypdf` extracts page by page, strips repeating running headers/footers (`Página X de Y`), and preserves `page_start`/`page_end` on every indexed chunk and API citation.
- **Section-aware chunking over naive fixed windows:** detects both Markdown headings and structured PDF clause headers (`CL-4.2 — ...`, `POL-REF-07 — ...`), raising `hybrid` Recall@3 from **53.8% to 96.2%** (+42.4 pp).
- **Accent-aware SQLite FTS5 for Portuguese + exact codes:** uses `unicode61 remove_diacritics 2 tokenchars '-._'` so diacritics fold cleanly (`cobrança`/`cobranca`) while keeping hyphenated/dotted codes atomic.
- **Query-adaptive Reciprocal Rank Fusion:** applies balanced RRF (`k=60`) on paraphrased semantic queries and shifts weight toward lexical precision when structured identifiers (`CL-4.2`, `ERR-4092`) appear, preserving exact top-1 hits and lifting overall MRR to **0.936**.
- **Deterministic citation & strict-fact verifier:** validates `[chunk_id]` tags, retrieved-context membership, and lexical + numeric/code fidelity (handling both PT comma decimals like `1,5%` and EN dot decimals), achieving 100% hallucination blocking and 100% out-of-scope abstention.
- **Zero-key local mode vs cloud adapters:** defaults to deterministic offline providers so `pytest`, CI, and evaluators run in ~2 seconds with zero API spend, while **Google Gemini**, **Vertex AI**, and **Azure OpenAI** plug in via `.env`.

## Quickstart

### 1. Install & run tests

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS: source .venv/bin/activate
pip install -e ".[dev]"

ruff check .
pytest -v
```

### 2. Run the offline evaluation benchmark (or regenerate PDFs)

```bash
python -m eval.benchmark
# Or via CLI:
hybrid-rag-eval eval

# Optional: regenerate the 5 styled PDFs in data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Use the CLI locally

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "O que a CL-4.2 estabelece sobre juros e multa por atraso?" --mode hybrid
```

### 4. Run the FastAPI service (local or Docker)

```bash
uvicorn hybrid_rag_eval.api:app --reload
# Or with Docker Compose:
docker compose up --build
```

Endpoints:
- `GET /health` — index counts and active providers
- `POST /ingest` — JSON document ingestion (`section_aware` or `fixed_size`)
- `POST /ingest/pdf` — multipart `.pdf` upload with automatic extraction, page mapping, and indexing
- `POST /query` — retrieval (`bm25`, `vector`, or `hybrid`), cited answer, PDF page citations, and verification report

### 5. Activate Cloud Providers (Gemini / Vertex AI / Azure OpenAI)

Copy `.env.example` to `.env` and set `EMBEDDING_PROVIDER` and/or `LLM_PROVIDER`:

```env
# Google Gemini Developer API
EMBEDDING_PROVIDER=gemini
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key

# Google Cloud Vertex AI
EMBEDDING_PROVIDER=vertex_ai
LLM_PROVIDER=vertex_ai
VERTEX_PROJECT_ID=your-gcp-project
VERTEX_LOCATION=us-central1
VERTEX_ACCESS_TOKEN=your-oauth-token

# Azure OpenAI
EMBEDDING_PROVIDER=azure_openai
LLM_PROVIDER=azure_openai
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_API_KEY=your-key
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o-mini
```

## Project Layout

```text
hybrid-rag-eval/
├── .github/workflows/ci.yml        # ruff + pytest + offline eval smoke check
├── data/corpus/                    # 5 styled Portuguese enterprise PDFs
├── scripts/generate_corpus_pdfs.py # reproducible ReportLab PDF generator
├── eval/                           # 32-query PT-BR dataset + runner + reports
├── src/hybrid_rag_eval/            # PDF extractor, chunking, SQLite FTS5/vector, RRF, providers, verifier, API, CLI
├── tests/                          # unit & integration tests (0 external API calls)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                       # Portuguese (primary)
└── README.en.md                    # English mirror
```
