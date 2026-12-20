[Português](README.md) | **English**

# hybrid-rag-eval

Hybrid Retrieval-Augmented Generation (**SQLite FTS5 BM25 + dense vector search + Reciprocal Rank Fusion**) with mandatory sentence-level citation verification and an offline evaluation harness.

## Problem & Why Naive RAG Fails

1. **Dense-only retrieval drops exact identifiers:** pure vector search struggles with opaque clause numbers (`CL-4.2`), policy IDs (`POL-REF-07`), SLA tiers (`SLA-T1`), and API error codes (`ERR-4092`).
2. **Fixed-size chunking breaks logical clauses:** character sliding windows split headings from numerical thresholds, degrading recall even when the right document is indexed.
3. **Unverified generation leaks hallucinations:** without deterministic post-generation citation checking, LLMs can fabricate chunk IDs, alter percentages/day counts, or answer out-of-scope questions instead of abstaining.

## Architecture

```mermaid
flowchart LR
    Docs["Enterprise Corpus<br/>(MSA, Billing, SLA, DPA, API)"] --> Chunk["Chunking<br/>fixed_size vs section_aware"]
    Chunk --> FTS["SQLite FTS5<br/>BM25 Lexical Index"]
    Chunk --> Vec["SQLite Float32 Store<br/>Cosine Vector Index"]

    Query["User Query"] --> FTS
    Query --> Emb["Embedding Provider<br/>local / Gemini / Vertex AI / Azure OpenAI"]
    Emb --> Vec

    FTS --> RRF["Reciprocal Rank Fusion<br/>(RRF, k=60)"]
    Vec --> RRF
    RRF --> Gen["Grounded Generator<br/>Mandatory [chunk_id] per sentence"]
    Gen --> Ver["Citation & Fact Verifier<br/>ID check + token/number guard"]
    Ver --> API["FastAPI (/query) & CLI<br/>Answer + Citations + Verification"]

    Eval["Offline Eval Suite (eval/)<br/>32 queries + 6 adversarial checks"] -.-> RRF
    Eval -.-> Ver
```

## Evaluation Results

Measured locally via `python -m eval.benchmark` on the included 5-document enterprise corpus and 32-query reference set (`eval/dataset.json`: 10 exact-code, 10 semantic paraphrase, 6 hybrid, and 6 unanswerable out-of-scope queries), plus 6 adversarial hallucination checks.

### Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 29 | 50.0% | 50.0% | 0.455 | 100.0% | 83.3% | 0.95 ms |
| `fixed_size` | `vector` | 29 | 42.3% | 50.0% | 0.404 | 100.0% | 83.3% | 1.68 ms |
| `fixed_size` | `hybrid` | 29 | 57.7% | 65.4% | 0.511 | 100.0% | 83.3% | 2.08 ms |
| `section_aware` | `bm25` | 26 | 73.1% | 80.8% | 0.712 | 100.0% | 100.0% | 0.61 ms |
| `section_aware` | `vector` | 26 | 61.5% | 69.2% | 0.551 | 100.0% | 83.3% | 1.39 ms |
| **`section_aware`** | **`hybrid`** | **26** | **92.3%** | **96.2%** | **0.760** | **100.0%** | **83.3%** | **1.77 ms** |

### Query-Type Breakdown (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.950 | 30.0% | 0.300 | 100.0% | 1.000 |
| `vector` | 20.0% | 0.125 | 80.0% | 0.708 | 100.0% | 1.000 |
| `hybrid` | 100.0% | 0.900 | 80.0% | 0.475 | 100.0% | 1.000 |

### Unsupported-Answer Guard Audit

Deterministic verification (`src/hybrid_rag_eval/verifier.py`) blocked **6/6 (100.0%)** adversarial cases:

- Missing citation on a factual sentence
- Fabricated chunk ID not present in retrieved context (`ERR-2041` class)
- Altered percentage (`5.0%` vs `1.5%`) with a real chunk ID
- Altered day count (`60 calendar days` vs `30 calendar days`) with a real chunk ID
- Wrong clause reference (`CL-8.9` vs `CL-4.2`) with a real chunk ID
- Unrelated claim attached to a real chunk ID

## Key Engineering Decisions & Trade-offs

- **Section-aware chunking over naive fixed windows:** preserving Markdown heading hierarchy raised `hybrid` Recall@3 from **57.7% to 92.3%** (+34.6 pp) by keeping clause identifiers attached to their binding numbers and exceptions. Trade-off: requires structured headings (falls back cleanly when headings are absent).
- **Custom SQLite FTS5 tokenizer for exact codes:** configured `unicode61 tokenchars '-._'` with safe quoted OR queries so `CL-4.2`, `POL-REF-07`, and `ERR-4092` are indexed as atomic tokens without breaking on FTS5 hyphen negation syntax.
- **Scale-free rank fusion (RRF):** BM25 unbounded scores and cosine similarity `[-1, 1]` scores are not directly comparable; Reciprocal Rank Fusion (`k=60`) combines both rankings without per-corpus score calibration while retaining full rank provenance (`bm25_rank`, `vector_rank`).
- **Deterministic citation & strict-fact verifier:** every generated sentence is parsed for `[chunk_id]` tags, validated against the retrieved set, and checked for lexical + numeric/code grounding (explicit numbers, percentages, and clause codes asserted in the answer must appear in the cited chunk).
- **Zero-key local mode vs cloud adapters:** defaults to a deterministic offline embedder and extractive grounded generator so `pytest`, CI, and evaluators run in under 2 seconds with zero API spend. Production adapters for **Google Gemini**, **Vertex AI**, and **Azure OpenAI** plug in via environment variables with zero code changes (REST via `httpx`, verified in unit tests via `httpx.MockTransport`).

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

### 2. Run the offline evaluation benchmark

```bash
python -m eval.benchmark
# Or via the CLI:
hybrid-rag-eval eval
```

Writes fresh results to `eval/report.md` and `eval/report.json`.

### 3. Use the CLI locally

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "What does CL-4.2 specify about late fees?" --mode hybrid
```

### 4. Run the FastAPI service (local or Docker)

```bash
uvicorn hybrid_rag_eval.api:app --reload
# Or with Docker Compose:
docker compose up --build
```

Endpoints:
- `GET /health` — index counts and active providers
- `POST /ingest` — chunk (`section_aware` or `fixed_size`), embed, and index documents
- `POST /query` — retrieve (`bm25`, `vector`, or `hybrid`), generate cited answer, and return verification report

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
├── .github/workflows/ci.yml   # ruff + pytest + offline eval smoke check
├── data/corpus/               # 5 synthetic enterprise markdown documents
├── eval/                      # 32-query reference dataset + benchmark runner + reports
├── src/hybrid_rag_eval/       # chunking, SQLite FTS5/vector store, RRF, providers, verifier, API, CLI
├── tests/                     # unit & integration tests (0 external API calls)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                  # Portuguese (primary)
└── README.en.md               # English mirror
```
