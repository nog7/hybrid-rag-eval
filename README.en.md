[Português](README.md) | **English**

# hybrid-rag-eval

Hybrid Retrieval-Augmented Generation over a heterogeneous omnichannel retail knowledge base (**SQLite FTS5 BM25 + dense vector search + query-adaptive Reciprocal Rank Fusion**) spanning 10 multi-page corporate PDFs, Markdown, and plain text, with PDF page provenance, deterministic sentence-level citation verification, and an offline evaluation harness.

## Problem & Why Naive RAG Fails

1. **Dense-only retrieval drops exact operational codes:** vector embeddings struggle with POS/WMS error codes (`PDV-504`, `NFE-902`, `WMS-318`), commercial policies (`POL-TRK-01`, `MKT-04`), contract clauses (`CL-5.4`), and warranty SKUs (`GAR-EST-24M`).
2. **Lexical-only (BM25) misses colloquial user questions:** customers and store staff rarely type internal jargon (*"sangria"*, *"Clique e Retire"*, *"quebra operacional"*, *"code freeze"*) — they ask in everyday Portuguese.
3. **Fixed-size chunking and unverified generation break trust:** sliding character windows split clauses and tables across PDF pages, and without deterministic post-generation checks LLMs fabricate chunk IDs or alter deadlines and amounts.

## Architecture

```mermaid
flowchart LR
    Docs["Lojas Aurora Varejo S.A. (14 PT-BR docs)<br/>10 multi-page PDFs (20 pages) + 2 MD + 2 TXT"] --> Ingest["Multi-Format Extractor<br/>pypdf (cleanup + page map) / MD / TXT"]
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

## Case Study: *Lojas Aurora Varejo S.A.* Knowledge Base (14 Documents)

The corpus models a fictitious Brazilian omnichannel retailer (*Appliances, Furniture, Home & Tech*, 42 physical stores, e-commerce, marketplace, and 3 Distribution Centers: `CD-SP01`, `CD-MG02`, `CD-PE03`), with **14 interconnected documents** in `data/corpus/` (reproducibly built via `scripts/generate_corpus_pdfs.py`):

**10 multi-page styled corporate PDFs (2 pages each · 20 PDF pages total):**
1. `01_politica_trocas_devolucoes.pdf` — Returns & Refunds: online withdrawal (`POL-TRK-01`), in-store exchange, custom furniture (`LIN-MOVEIS-SOB`), and refund timelines (`POL-EST-09`)
2. `02_manual_logistica_cds_frete.pdf` — Logistics: regional DCs (`CD-SP01`, `CD-MG02`, `CD-PE03`), 14:00 cut-off, free shipping (`POL-FRT-04`), and Click & Collect
3. `03_contrato_transportadoras_2026.pdf` — Legal Carrier Contract in **classic Times-Roman (no banner)**: OTIF SLA (`CL-3.2`), loss indemnity (`CL-5.4`), digital POD (`CL-8.1`), and IPCA adjustment (`CL-10.3`)
4. `04_manual_operacao_lojas_pdv.pdf` — Physical Store Ops: register float, cash drops, offline NFC-e contingency (`PDV-504`), tax rejection (`NFE-902`), and Curve-A cycle counts
5. `05_politica_credito_crediario_pix.pdf` — Finance & Payments: PIX discount (`POL-PIX-02`), Aurora Card 10x, Private Credit (`POL-CRD-08`), and anti-fraud review
6. `06_guia_garantia_estendida_assistencia.pdf` — After-Sales: counter swaps for small appliances, Extended Warranty (`GAR-EST-12M`, `GAR-EST-24M`), and 30-day repair limit
7. `07_manual_prevencao_perdas_auditoria.pdf` — Loss Prevention: shrinkage target (0.85%), blind receiving (`PER-01`), receipt void controls (`PER-02`), and surprise audits (`PER-04`)
8. `08_politica_fornecedores_marketplace.pdf` — Marketplace: category commissions (`MKT-01`), seller SLA/quarantine (`MKT-04`), and co-op marketing funds
9. `09_guia_comissoes_metas_rh_lojas.pdf` — Retail HR: store sales commission tiers, 6x1 schedules, and regional supervisor travel expense reimbursement (intentional overlap on *reembolso*)
10. `10_manual_ti_erp_wms_integracoes.pdf` — Retail IT with Courier/JSON blocks: inventory sync, `WMS-318`, `ERP-701`, and `API-429`

**4 non-PDF operational documents (Markdown & plain text):**
11. `11_clube_aurora_fidelidade.md` — Loyalty Club rules (Bronze/Silver/Gold tiers, points expiration, voucher redemption, birthday cashback)
12. `12_faq_sac_atendimento.md` — Omnichannel Support FAQ (address changes post-NF-e, 3 delivery attempts, furniture assembly)
13. `13_ata_comite_black_friday_2026.txt` — Plain-text executive meeting minutes (`DECISÃO 1` to `DECISÃO 4`: code freeze, temp DC staffing, discount cap, 24x7 war room)
14. `14_comunicado_fechamento_cd_antigo.txt` — Internal email (`De:/Para:/Assunto:`) announcing `CD-SP00` (Guarulhos) decommissioning and inventory migration to `CD-SP01`

## Evaluation Results

Measured locally via `python -m eval.benchmark` across all **14 documents** (62–85 chunks) and **40 Portuguese queries** (`eval/dataset.json`: 12 exact-code, 14 colloquial semantic paraphrases avoiding internal jargon, 8 hybrid, and 6 out-of-scope), plus 6 adversarial hallucination checks.

### Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 85 | 67.7% | 67.7% | 0.569 | 100.0% | 83.3% | 1.98 ms |
| `fixed_size` | `vector` | 85 | 44.1% | 55.9% | 0.384 | 100.0% | 83.3% | 4.16 ms |
| `fixed_size` | `hybrid` | 85 | 64.7% | 70.6% | 0.587 | 100.0% | 83.3% | 4.87 ms |
| `section_aware` | `bm25` | 62 | 88.2% | 94.1% | 0.837 | 100.0% | 83.3% | 1.96 ms |
| `section_aware` | `vector` | 62 | 58.8% | 70.6% | 0.520 | 100.0% | 83.3% | 3.00 ms |
| **`section_aware`** | **`hybrid`** | **62** | **94.1%** | **97.1%** | **0.919** | **100.0%** | **83.3%** | **4.20 ms** |

### Query-Type Breakdown (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 71.4% | 0.604 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.304 | 71.4% | 0.538 | 87.5% | 0.812 |
| **`hybrid`** | **100.0%** | **1.000** | **85.7%** | **0.804** | **100.0%** | **1.000** |

### Unsupported-Answer Guard Audit

Deterministic verification (`src/hybrid_rag_eval/verifier.py`) blocked **6/6 (100.0%)** adversarial cases:

- Missing citation on a factual sentence
- Fabricated chunk ID not present in retrieved context
- Altered deadline (`45 dias corridos` vs `7 dias corridos`) attached to a real chunk ID
- Altered weight limit (`80 kg` vs `30 kg`) attached to a real chunk ID
- Wrong policy code (`POL-TRK-99` vs `POL-TRK-01`) attached to a real chunk ID
- Unrelated claim attached to a real chunk ID

## Key Engineering Decisions & Trade-offs

- **Generalized `section_aware` chunking across multi-layout documents:** handles Markdown headings, Brazilian legal clauses (`CLÁUSULA 3ª (CL-3.2)`), decimal policies (`1. ...`), operational codes (`PDV-504`, `PER-01`), meeting minutes (`DECISÃO N`), and emails (`Assunto:`), raising `hybrid` Recall@3 from **64.7% to 94.1%** (+29.4 pp) and MRR from **0.587 to 0.919**.
- **Genuine hybrid synergy on colloquial queries:** on the 14 natural-language paraphrases without internal jargon, `hybrid` achieved **85.7% Recall@3 and 0.804 MRR**, outperforming **both** standalone retrievers (`bm25`: 71.4% / 0.604; `vector`: 71.4% / 0.538).
- **Multi-page PDF extraction with exact page citations:** `pypdf` extracts page by page, strips repeating headers/footers (`Página X de Y`), and preserves `page_start`/`page_end` (e.g., page 1 vs page 2) on every chunk and API citation.
- **Accent-aware SQLite FTS5 for Portuguese + exact codes:** uses `unicode61 remove_diacritics 2 tokenchars '-._'` to fold accents while keeping hyphenated and dotted identifiers atomic.
- **Deterministic citation verifier tuned for legal Portuguese:** handles abbreviations like `Art. 49`, `S.A.`, and comma decimals (`1,5%`, `96,5%`), maintaining **100% valid citations** and **100% adversarial hallucination blocking**.
- **Zero-key local mode vs cloud adapters:** runs offline in ~3 seconds for CI and evaluators with zero API spend, while **Google Gemini**, **Vertex AI**, and **Azure OpenAI** plug in via `.env`.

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

# Optional: regenerate all 14 documents (10 multi-page PDFs + 2 MD + 2 TXT) in data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Use the CLI locally

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Em quantas horas um pedido Clique e Retire fica pronto na filial?" --mode hybrid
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
- `POST /ingest/pdf` — multipart `.pdf` upload with extraction and page tracking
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
├── data/corpus/                    # 14 Lojas Aurora retail docs (10 multi-page PDFs + 2 MD + 2 TXT)
├── scripts/generate_corpus_pdfs.py # reproducible retail corpus generator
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
