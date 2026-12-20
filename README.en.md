[Português](README.md) | **English**

# hybrid-rag-eval

Hybrid Retrieval-Augmented Generation over heterogeneous enterprise corpora (**SQLite FTS5 BM25 + dense vector search + query-adaptive Reciprocal Rank Fusion**) spanning multi-layout PDFs, Markdown, and plain text, with PDF page provenance, deterministic sentence-level citation verification, and an offline evaluation harness.

## Problem & Why Naive RAG Fails

1. **Dense-only retrieval drops exact identifiers:** pure vector search struggles with clause numbers (`CL-4.2`), audit findings (`AUD-2026-02`), SLA tiers (`SLA-T1`), and API error codes (`ERR-4092`).
2. **Fixed-size chunking breaks heterogeneous structures:** character sliding windows cut across legal clauses, financial tables, meeting minutes, and emails, degrading recall and MRR even when the right document is indexed.
3. **Vocabulary collisions and unverified generation mislead users:** real corpora mix overlapping terms (e.g., *employee travel expense reimbursement* in HR vs *SaaS subscription refund* in Finance). Without deterministic post-generation checks, LLMs confuse contexts, fabricate chunk IDs, or alter numbers.

## Architecture

```mermaid
flowchart LR
    Docs["Heterogeneous Corpus (12 PT-BR docs)<br/>8 distinct PDFs + 2 Markdown + 2 TXT"] --> Ingest["Multi-Format Extractor<br/>pypdf (cleanup + page map) / MD / TXT"]
    Ingest --> Chunk["Comparable Chunking<br/>fixed_size vs generalized section_aware"]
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

    Eval["Offline Eval Suite (eval/)<br/>40 PT-BR queries + 6 adversarial checks"] -.-> RRF
    Eval -.-> Ver
```

## Heterogeneous Enterprise Corpus (12 Portuguese Documents)

To avoid single-template bias, `data/corpus/` combines **12 realistic documents across 3 file formats and 8 distinct PDF visual designs** (reproducibly built with `scripts/generate_corpus_pdfs.py`), including deliberate cross-domain vocabulary collisions (*reembolso*, *60 dias*, *auditoria*):

**8 styled PDFs with distinct layouts and heading conventions:**
- `contrato_msa_2026.pdf` — Classic legal contract in Times-Roman without banner (`CLÁUSULA 2ª (CL-2.1)` to `CLÁUSULA 11ª`, `§ 1º`, `§ 2º`)
- `politica_reembolso_cobranca.pdf` — Financial policy with decimal sections (`1.` to `5.`) and SLA credit table (`POL-CRD-14`)
- `runbook_sla_incidentes.pdf` — SRE operational runbook (`SLA-T1`, `SEV-1`, `SEV-2`, `RUN-ESC-04`, `RUN-DR-08`)
- `adendo_lgpd_seguranca.pdf` — LGPD/DPA regulatory security addendum (`DPA-3.2`, `DPA-5.1`, `SEC-KEY-02`, `SEC-RET-09`)
- `manual_operacoes_api.pdf` — Engineering API reference with Courier JSON/HTTP blocks (`LIM-BATCH-500`, `ERR-2041` to `ERR-5108`)
- `playbook_comercial_descontos.pdf` — Sales playbook **with zero codes in headings**, discount approval table, PoC rules, and clawback
- `relatorio_auditoria_iso27001.pdf` — Internal ISO/IEC 27001 audit report (`AUD-2026-01` to `AUD-2026-04`)
- `guia_beneficios_rh_2026.pdf` — HR hybrid-work, travel reimbursement, and certification budget guide (intentional collision on *reembolso*)

**4 non-PDF corporate sources (Markdown & plain text):**
- `faq_suporte_clientes.md` — Support knowledge base / FAQ in Markdown (API key revocation, SAML/OIDC SSO, audit log retention, burst quotas)
- `catalogo_planos_precos.md` — SaaS plan pricing catalog (Starter, Growth, Enterprise, CMEK and TAM add-ons)
- `ata_comite_arquitetura_q1.txt` — Plain-text architecture meeting minutes (`DECISÃO 1` to `DECISÃO 3`: PostgreSQL 16, PII Redactor, FinOps cap)
- `comunicado_migracao_v3.txt` — Plain-text corporate email (`De:`, `Para:`, `Assunto:`) announcing API v2 deprecation and `X-API-Version` header

## Evaluation Results

Measured locally via `python -m eval.benchmark` across all **12 documents** (58–62 chunks) and **40 Portuguese queries** (`eval/dataset.json`: 12 exact-code, 14 semantic paraphrases across all 12 documents, 8 hybrid, and 6 out-of-scope near-misses), plus 6 adversarial hallucination checks.

### Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 62 | 70.6% | 70.6% | 0.632 | 100.0% | 83.3% | 1.73 ms |
| `fixed_size` | `vector` | 62 | 55.9% | 58.8% | 0.453 | 100.0% | 83.3% | 2.88 ms |
| `fixed_size` | `hybrid` | 62 | 70.6% | 73.5% | 0.654 | 100.0% | 83.3% | 3.87 ms |
| `section_aware` | `bm25` | 58 | 94.1% | 97.1% | 0.899 | 100.0% | 83.3% | 1.30 ms |
| `section_aware` | `vector` | 58 | 67.7% | 73.5% | 0.627 | 100.0% | 83.3% | 2.59 ms |
| **`section_aware`** | **`hybrid`** | **58** | **97.1%** | **100.0%** | **0.909** | **100.0%** | **83.3%** | **3.86 ms** |

### Query-Type Breakdown (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.944 | 85.7% | 0.804 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.153 | 85.7% | 0.857 | 100.0% | 0.938 |
| **`hybrid`** | **100.0%** | **0.944** | **92.9%** | **0.827** | **100.0%** | **1.000** |

### Unsupported-Answer Guard Audit

Deterministic verification (`src/hybrid_rag_eval/verifier.py`) blocked **6/6 (100.0%)** adversarial cases:

- Missing citation on a factual sentence
- Fabricated chunk ID not present in retrieved context (`ERR-2041` class)
- Altered percentage (`5,0%` vs `1,5%`) attached to a real chunk ID
- Altered day count (`60 dias corridos` vs `30 dias corridos`) attached to a real chunk ID
- Wrong clause reference (`CL-8.9` vs `CL-4.2`) attached to a real chunk ID
- Unrelated claim attached to a real chunk ID

## Key Engineering Decisions & Trade-offs

- **Generalized `section_aware` chunking across real layouts:** detects Markdown headings (`##`), Brazilian legal clauses (`CLÁUSULA 4ª (CL-4.2)`), numbered policies (`1. Alçadas...`), code-prefixed findings (`AUD-2026-01`, `ERR-4092`), meeting decisions (`DECISÃO 1 — ...`), and emails (`Assunto:`), raising `hybrid` Recall@3 from **70.6% to 97.1%** (+26.5 pp) and MRR from **0.654 to 0.909**.
- **PDF extraction with page provenance and chrome stripping:** `pypdf` extracts page by page, strips repeating footers (`Página X de Y`), and preserves `page_start`/`page_end` on every indexed chunk and API citation.
- **Accent-aware SQLite FTS5 for Portuguese + exact codes:** uses `unicode61 remove_diacritics 2 tokenchars '-._'` so diacritics fold cleanly (`cobrança`/`cobranca`) while keeping hyphenated/dotted codes atomic.
- **Query-adaptive Reciprocal Rank Fusion:** applies balanced RRF (`k=60`) on paraphrased semantic queries — where hybrid outperformed **both** individual retrievers (`92.9%` R@3 vs `85.7%` BM25 and `85.7%` vector) — and shifts weight toward lexical precision when structured codes (`CL-4.2`, `AUD-2026-02`) appear.
- **Deterministic citation & strict-fact verifier:** validates `[chunk_id]` tags, retrieved-context membership, and lexical + numeric/code fidelity (handling PT comma decimals like `1,5%` and thousands `3.000`), achieving 100% valid citations and 100% adversarial hallucination blocking.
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

### 2. Run the offline evaluation benchmark (or regenerate the corpus)

```bash
python -m eval.benchmark
# Or via CLI:
hybrid-rag-eval eval

# Optional: regenerate all 12 documents (8 PDFs + 2 MD + 2 TXT) in data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Use the CLI locally

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Qual o teto diário para alimentação e hotel quando um colaborador viaja a trabalho?" --mode hybrid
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
├── data/corpus/                    # 12 heterogeneous PT-BR docs (8 distinct PDFs + 2 MD + 2 TXT)
├── scripts/generate_corpus_pdfs.py # reproducible multi-layout corpus generator
├── eval/                           # 40-query PT-BR dataset + runner + reports
├── src/hybrid_rag_eval/            # PDF/MD/TXT extractor, chunking, SQLite FTS5/vector, RRF, providers, verifier, API, CLI
├── tests/                          # unit & integration tests (0 external API calls)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                       # Portuguese (primary)
└── README.en.md                    # English mirror
```
