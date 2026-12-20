<div align="center">

[Português](README.md) · **English**

# `hybrid-rag-eval`

**Hybrid RAG with deterministic sentence-level citation verification and offline evaluation.**  
<sub>SQLite FTS5 BM25 · Vector Search · Query-Adaptive Reciprocal Rank Fusion · Multi-Page PDFs · FastAPI</sub>

<br/>

[![CI](https://img.shields.io/github/actions/workflow/status/nog7/hybrid-rag-eval/ci.yml?branch=main&style=flat-square&label=CI&color=0F766E)](https://github.com/nog7/hybrid-rag-eval/actions)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1E293B?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-0F766E?style=flat-square&logo=fastapi&logoColor=white)
![Zero-Key Offline Mode](https://img.shields.io/badge/Offline%20Mode-Zero%20API%20Key-334155?style=flat-square)
![License MIT](https://img.shields.io/badge/License-MIT-475569?style=flat-square)

<br/>

[Architecture](#architecture) · [Benchmark Results](#evaluation-results) · [Live Output](#real-execution-examples) · [Engineering Trade-offs](#key-engineering-decisions--trade-offs) · [Quickstart](#quickstart)

</div>

---

### Evaluation Snapshot (`eval/` · 14 docs · 40 PT-BR queries)

| Recall@3 (`section_aware` + `hybrid`) | MRR | Valid Citations | Adversarial Guard | Avg Latency |
| :---: | :---: | :---: | :---: | :---: |
| **`94.1%`** <sub>(+29.4 pp vs fixed)</sub> | **`0.919`** <sub>(vs 0.837 BM25)</sub> | **`100.0%`** <sub>(per-sentence verified)</sub> | **`6 / 6`** <sub>(100% blocked)</sub> | **`4.20 ms`** <sub>(local/offline)</sub> |

---

## Why Naive RAG Fails in Production

> [!IMPORTANT]
> **Core thesis — Evaluated before going live:** no retrieval or generation component ships without a reproducible offline benchmark (`eval/`), deterministic citation verification, and automated CI checks.

| Naive RAG Failure Mode | Real Retail Impact | How This Project Solves It |
| :--- | :--- | :--- |
| **Vector-only search** | Misses exact codes (`PDV-504`, `NFE-902`, `WMS-318`, `CL-5.4`) | **SQLite FTS5 BM25** with `tokenchars '-._'` tokenizer |
| **BM25-only search** | Misses colloquial questions lacking internal jargon (*"lunch & hotel"* vs *"food & lodging"*) | **Query-adaptive Hybrid RRF** combining semantic + lexical signals |
| **Fixed-size chunking** | Splits legal clauses, tables, and multi-page PDF headers mid-context | **Generalized `section_aware`** with exact PDF page map (`page_start`/`page_end`) |
| **Unverified generation** | Fabricates chunk IDs or alters deadlines and amounts | **Deterministic verifier** checking IDs, strict numbers, and abstention |

---

## Real Execution Examples

Queries run via CLI against the **14 documents of fictitious retailer _Lojas Aurora Varejo S.A._** (zero API keys required):

**1. Colloquial semantic paraphrase (no internal jargon — hits Page 2 of HR PDF):**
```bash
$ hybrid-rag-eval query "Qual o limite por dia de almoço e hotel quando um gestor visita outras unidades?" --mode hybrid

Answer (hybrid, 5.70 ms):
Os tetos corporativos aprovados sem exceção são: alimentação até R$ 110,00 por dia (vedadas
bebidas alcoólicas), hospedagem até R$ 380,00 por diária e ressarcimento de veículo próprio
a R$ 1,35 por quilômetro rodado comprovado via GPS do RotaCorp [09_guia_comissoes_metas_rh_lojas::sec::002].

Verification: passed=True abstained=False coverage=100% support=1.00
Citations:
  - [09_guia_comissoes_metas_rh_lojas::sec::002] Guia de Comissões de Vendas, Jornadas e Reembolso de Viagens (RH) > 2. Reembolso de Despesas em Viagens de Supervisores Regionais (p. 2)
```

**2. Exact POS error code (hits Page 1 of Store Operations Manual PDF):**
```bash
$ hybrid-rag-eval query "Em quantas horas as notas em contingência do código PDV-504 devem ser transmitidas?" --mode hybrid

Answer (hybrid, 6.20 ms):
O código PDV-504 é exibido quando o terminal perde comunicação com a SEFAZ estadual por mais
de 15 segundos durante a finalização da venda [04_manual_operacao_lojas_pdv::sec::002]. Assim
que a internet retornar, o concentrador da loja transmite automaticamente as notas em
contingência dentro do prazo legal máximo de 24 horas [04_manual_operacao_lojas_pdv::sec::002].

Verification: passed=True abstained=False coverage=100% support=1.00
Citations:
  - [04_manual_operacao_lojas_pdv::sec::002] Manual de Operações de Loja Física, Caixa e Contingência PDV > PDV-504 — Contingência Offline da NFC-e por Queda de Internet (p. 1)
```

---

## Architecture

```mermaid
flowchart LR
    classDef source fill:#0F172A,stroke:#38BDF8,stroke-width:1.5px,color:#F8FAFC
    classDef index fill:#1E293B,stroke:#94A3B8,stroke-width:1.2px,color:#F8FAFC
    classDef core fill:#0F4C5C,stroke:#2DD4BF,stroke-width:1.8px,color:#F8FAFC
    classDef guard fill:#312E81,stroke:#818CF8,stroke-width:1.5px,color:#F8FAFC
    classDef eval fill:#334155,stroke:#CBD5E1,stroke-dasharray:4 4,color:#F8FAFC

    Docs["Lojas Aurora Varejo S.A.<br/>10 multi-page PDFs + 2 MD + 2 TXT"]:::source --> Extract["Multi-Format Extractor<br/>pypdf + page provenance"]:::index
    Extract --> Chunk["Comparable Chunking<br/>fixed_size vs section_aware"]:::index
    Chunk --> FTS["SQLite FTS5<br/>BM25 + remove_diacritics"]:::index
    Chunk --> Vec["SQLite Float32<br/>Cosine Vector Search"]:::index

    Query["User Query"]:::source --> FTS
    Query --> Emb["Embeddings<br/>local / Gemini / Vertex / Azure"]:::index
    Emb --> Vec

    FTS --> RRF["Query-Adaptive<br/>Reciprocal Rank Fusion (RRF)"]:::core
    Vec --> RRF
    RRF --> Gen["Grounded Generator<br/>[chunk_id] per sentence"]:::core
    Gen --> Ver["Deterministic Verifier<br/>IDs + strict numeric facts"]:::guard
    Ver --> API["FastAPI & CLI<br/>Answer + PDF Page + Audit"]:::source

    Eval["Offline Eval Suite (eval/)<br/>40 queries + 6 adversarial checks"]:::eval -.-> RRF
    Eval -.-> Ver
```

---

## Evaluation Results

Reproducibly measured via `python -m eval.benchmark` across **14 heterogeneous documents** (62–85 chunks) and **40 Portuguese queries** (`eval/dataset.json`: 12 exact-code, 14 colloquial paraphrases avoiding internal jargon, 8 hybrid, and 6 out-of-scope).

### Overall Matrix (`Chunking × Retriever`)

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention | Avg Latency |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `fixed_size` | `bm25` | 85 | `67.7%` | `67.7%` | `0.569` | `100.0%` | `83.3%` | `1.98 ms` |
| `fixed_size` | `vector` | 85 | `44.1%` | `55.9%` | `0.384` | `100.0%` | `83.3%` | `4.16 ms` |
| `fixed_size` | `hybrid` | 85 | `64.7%` | `70.6%` | `0.587` | `100.0%` | `83.3%` | `4.87 ms` |
| `section_aware` | `bm25` | 62 | `88.2%` | `94.1%` | `0.837` | `100.0%` | `83.3%` | `1.96 ms` |
| `section_aware` | `vector` | 62 | `58.8%` | `70.6%` | `0.520` | `100.0%` | `83.3%` | `3.00 ms` |
| **`section_aware`** | **`hybrid`** | **62** | **`94.1%`** | **`97.1%`** | **`0.919`** | **`100.0%`** | **`83.3%`** | **`4.20 ms`** |

### Query-Type Breakdown (`section_aware`)

| Retriever | Exact-Code (R@3 / MRR) | Colloquial Paraphrase (R@3 / MRR) | Hybrid (R@3 / MRR) |
| :--- | :---: | :---: | :---: |
| `bm25` | `100.0%` / `1.000` | `71.4%` / `0.604` | `100.0%` / `1.000` |
| `vector` | `25.0%` / `0.304` | `71.4%` / `0.538` | `87.5%` / `0.812` |
| **`hybrid`** | **`100.0%` / `1.000`** | **`85.7%` / `0.804`** | **`100.0%` / `1.000`** |

> [!TIP]
> **Genuine hybrid synergy on colloquial queries:** without repeating internal retail jargon, `hybrid` achieved **85.7% Recall@3 and 0.804 MRR**, beating **both** standalone retrievers by **+14.3 pp Recall@3** and **+0.200 MRR**.

<details>
<summary><strong>Adversarial Hallucination Guard Audit (6/6 blocked — click to expand)</strong></summary>

<br/>

Deterministic verification (`src/hybrid_rag_eval/verifier.py`) blocked **100% (6/6)** simulated unsupported answers:

| Adversarial Case | Expected Behavior | Result |
| :--- | :--- | :---: |
| Factual sentence missing `[chunk_id]` | Block | Blocked |
| Fabricated `chunk_id` outside retrieved context | Block | Blocked |
| Altered deadline (`45 dias corridos` vs `7 dias corridos`) with real citation | Block | Blocked |
| Altered weight limit (`80 kg` vs `30 kg`) with real citation | Block | Blocked |
| Altered policy code (`POL-TRK-99` vs `POL-TRK-01`) with real citation | Block | Blocked |
| Unrelated claim attached to a real chunk | Block | Blocked |

</details>

---

## Case Study: *Lojas Aurora Varejo S.A.*

The corpus models a fictitious Brazilian omnichannel retailer (**42 physical stores, e-commerce, marketplace, and 3 DCs**: `CD-SP01`, `CD-MG02`, `CD-PE03`), with **14 heterogeneous documents** and deliberate vocabulary overlaps (*regional supervisor travel reimbursement* vs *customer order refund*).

<details>
<summary><strong>Full 14-document catalog (10 multi-page PDFs + 2 Markdown + 2 TXT — click to expand)</strong></summary>

<br/>

**10 multi-page styled corporate PDFs (2 pages each · 20 pages total):**
1. `01_politica_trocas_devolucoes.pdf` — Returns & Refunds (`POL-TRK-01`, `LIN-MOVEIS-SOB`, `POL-EST-09`).
2. `02_manual_logistica_cds_frete.pdf` — Logistics: regional DCs, 14:00 cut-off, free shipping (`POL-FRT-04`), Click & Collect.
3. `03_contrato_transportadoras_2026.pdf` — Legal Carrier Contract in **Times-Roman (no banner)**: OTIF (`CL-3.2`), loss indemnity (`CL-5.4`), digital POD (`CL-8.1`), IPCA (`CL-10.3`).
4. `04_manual_operacao_lojas_pdv.pdf` — Store Ops: float, cash drops, offline NFC-e (`PDV-504`), tax rejection (`NFE-902`), Curve-A cycle count.
5. `05_politica_credito_crediario_pix.pdf` — Finance: PIX discount (`POL-PIX-02`), Aurora Card 10x, Private Credit (`POL-CRD-08`), anti-fraud desk.
6. `06_guia_garantia_estendida_assistencia.pdf` — After-Sales: counter swaps, Extended Warranty (`GAR-EST-12M`/`24M`), 30-day repair SLA.
7. `07_manual_prevencao_perdas_auditoria.pdf` — Loss Prevention: 0.85% shrinkage target, blind receiving (`PER-01`), void controls (`PER-02`), audits (`PER-04`).
8. `08_politica_fornecedores_marketplace.pdf` — Marketplace: commissions (`MKT-01`), seller SLA/quarantine (`MKT-04`), co-op marketing funds.
9. `09_guia_comissoes_metas_rh_lojas.pdf` — Retail HR: commission tiers, 6x1 schedules, supervisor travel reimbursement.
10. `10_manual_ti_erp_wms_integracoes.pdf` — Retail IT with JSON/Courier blocks: inventory sync and `WMS-318`, `ERP-701`, `API-429`.

**4 Markdown & plain-text operational documents:**
11. `11_clube_aurora_fidelidade.md` — Loyalty Club tiers (Bronze/Silver/Gold), points expiration, birthday cashback.
12. `12_faq_sac_atendimento.md` — Omnichannel Support FAQ (address changes post-NF-e, 3 delivery attempts, assembly).
13. `13_ata_comite_black_friday_2026.txt` — Executive Black Friday minutes (`DECISÃO 1..4`: code freeze, temp DC staffing, discount cap, war room).
14. `14_comunicado_fechamento_cd_antigo.txt` — Corporate email (`De:/Para:/Assunto:`) announcing `CD-SP00` shutdown and migration to `CD-SP01`.

</details>

---

## Key Engineering Decisions & Trade-offs

- **Generalized `section_aware` chunking across real layouts:** detects Markdown headings, Brazilian legal clauses (`CLÁUSULA 3ª (CL-3.2)`), decimal policies (`1. ...`), operational codes (`PDV-504`, `PER-01`), meeting minutes (`DECISÃO N`), and emails (`Assunto:`), raising `hybrid` Recall@3 from **64.7% to 94.1%** (+29.4 pp).
- **Multi-page PDF extraction with page citations:** `pypdf` extracts page by page, strips repeating headers/footers (`Página X de Y`), and preserves `page_start`/`page_end` on every indexed chunk and API citation.
- **Accent-aware SQLite FTS5 for Portuguese + exact codes:** `unicode61 remove_diacritics 2 tokenchars '-._'` folds diacritics while keeping hyphenated and dotted identifiers atomic.
- **Query-adaptive Reciprocal Rank Fusion:** uses balanced RRF (`k=60`) on conceptual queries and boosts lexical precision when explicit codes (`PDV-504`, `CL-5.4`) appear, keeping 100% exact top-1 hits without hurting paraphrases.
- **Deterministic citation & strict-fact verifier:** handles legal abbreviations (`Art. 49`, `S.A.`) and comma decimals (`1,5%`, `96,5%`), validating cited IDs and numeric/lexical fidelity.
- **Zero-key local mode vs cloud adapters:** runs `pytest`, CI, and benchmark in ~3s with zero API spend; REST adapters for **Google Gemini**, **Vertex AI**, and **Azure OpenAI** plug in via `.env`.

---

## Quickstart

### 1. Install, test, and run the benchmark (under 2 min)

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS: source .venv/bin/activate
pip install -e ".[dev]"

ruff check .
pytest -v
python -m eval.benchmark
```

### 2. Run via CLI or FastAPI service

```bash
# CLI ingestion & grounded query
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Em quantas horas um pedido Clique e Retire fica pronto na filial?" --mode hybrid

# HTTP API (local or Docker)
uvicorn hybrid_rag_eval.api:app --reload
# or: docker compose up --build
```

| Endpoint | Method | Purpose |
| :--- | :---: | :--- |
| `/health` | `GET` | Indexed document/chunk counts and active providers |
| `/ingest` | `POST` | JSON ingestion with chunking choice (`section_aware` / `fixed_size`) |
| `/ingest/pdf` | `POST` | Multipart `.pdf` upload with extraction and page tracking |
| `/query` | `POST` | Retrieval (`bm25` / `vector` / `hybrid`), cited answer with PDF page, and audit report |

<details>
<summary><strong>Configure cloud providers (Gemini / Vertex AI / Azure OpenAI) & project layout</strong></summary>

<br/>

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

</details>

---

<div align="center">
<sub><strong>Euller Nogueira</strong> · AI Engineer · Pillar 01 — Generative AI, RAG & Offline Evaluation · <a href="https://github.com/nog7">github.com/nog7</a></sub>
</div>
