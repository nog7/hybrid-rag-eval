**Português** | [English](README.en.md)

# hybrid-rag-eval

RAG híbrido sobre documentos PDF corporativos (**SQLite FTS5 BM25 + busca vetorial + Reciprocal Rank Fusion adaptativo**) com rastreabilidade de página, verificação determinística de citações por frase e suíte de avaliação offline.

## Problema e por que RAG ingênuo falha

1. **Busca apenas vetorial erra identificadores exatos:** embeddings densos perdem precisão em números de cláusulas (`CL-4.2`), códigos de política (`POL-REF-07`), níveis de SLA (`SLA-T1`) e códigos de erro de API (`ERR-4092`).
2. **Chunking de tamanho fixo quebra cláusulas e tabelas em PDFs:** janelas deslizantes de caracteres misturam cabeçalhos, rodapés e tabelas, separando o código da cláusula de seus prazos e percentuais.
3. **Geração sem lastro verificável vaza alucinações:** sem validação determinística pós-geração, LLMs inventam IDs de chunks, alteram percentuais/prazos ou respondem perguntas fora do escopo em vez de se abster.

## Arquitetura

```mermaid
flowchart LR
    Docs["Corpus em PDF (PT-BR)<br/>5 documentos corporativos estilizados"] --> PDF["Extrator PDF (pypdf)<br/>Limpeza de rodapés + mapa de páginas"]
    PDF --> Chunk["Chunking<br/>fixed_size vs section_aware"]
    Chunk --> FTS["SQLite FTS5<br/>BM25 + remove_diacritics"]
    Chunk --> Vec["SQLite Float32<br/>Índice Vetorial Cosseno"]

    Query["Pergunta do Usuário"] --> FTS
    Query --> Emb["Provedor de Embeddings<br/>local / Gemini / Vertex AI / Azure OpenAI"]
    Emb --> Vec

    FTS --> RRF["Reciprocal Rank Fusion<br/>Adaptativo (RRF)"]
    Vec --> RRF
    RRF --> Gen["Gerador com Lastro<br/>Citação [chunk_id] obrigatória por frase"]
    Gen --> Ver["Verificador de Citações e Fatos<br/>IDs válidos + guarda lexical/numérica"]
    Ver --> API["FastAPI (/ingest/pdf, /query) & CLI<br/>Resposta + Citações c/ Página + Auditoria"]

    Eval["Suíte Offline (eval/)<br/>32 perguntas PT-BR + 6 casos adversariais"] -.-> RRF
    Eval -.-> Ver
```

## Corpus em PDF (Português)

O repositório inclui 5 documentos PDF estilizados multipágina em `data/corpus/` (gerados de forma reproduzível via `scripts/generate_corpus_pdfs.py`, com cabeçalho executivo, tabelas, caixas de alerta e rodapé numerado):

- `contrato_msa_2026.pdf` — Contrato Master de Serviços SaaS (`CL-2.1`, `CL-4.2`, `CL-7.3`, `CL-9.4`, `CL-11.1`)
- `politica_reembolso_cobranca.pdf` — Política Financeira, Reembolso e Créditos de SLA (`POL-REF-07`, `POL-REF-12`, `POL-CRD-14`, `POL-INV-03`, `POL-TAX-09`)
- `runbook_sla_incidentes.pdf` — SLA, Severidades, Plantão On-Call e DR (`SLA-T1`, `SLA-T2`, `SEV-1`, `SEV-2`, `RUN-ESC-04`, `RUN-DR-08`)
- `adendo_lgpd_seguranca.pdf` — Adendo LGPD/DPA, Criptografia e Expurgo (`DPA-3.2`, `DPA-5.1`, `DPA-6.4`, `SEC-KEY-02`, `SEC-RET-09`)
- `manual_operacoes_api.pdf` — Manual Técnico da API e Catálogo de Erros (`LIM-BATCH-500`, `ERR-2041`, `ERR-4092`, `ERR-4290`, `ERR-5108`)

## Resultados da Avaliação

Medidos localmente com `python -m eval.benchmark` diretamente sobre os 5 PDFs em português e o conjunto de referência de 32 perguntas (`eval/dataset.json`: 10 códigos exatos, 10 paráfrases semânticas, 6 híbridas e 6 fora de escopo/sem resposta), além de 6 casos adversariais de alucinação.

### Matriz Geral de Recuperação e Lastro

| Chunking | Recuperador | Chunks | Recall@3 | Recall@5 | MRR | Citação Válida | Acurácia de Abstenção | Latência Média |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 45 | 53.8% | 57.7% | 0.444 | 100.0% | 100.0% | 1.49 ms |
| `fixed_size` | `vector` | 45 | 46.2% | 50.0% | 0.411 | 100.0% | 100.0% | 2.44 ms |
| `fixed_size` | `hybrid` | 45 | 53.8% | 61.5% | 0.498 | 100.0% | 100.0% | 3.19 ms |
| `section_aware` | `bm25` | 31 | 92.3% | 92.3% | 0.904 | 100.0% | 100.0% | 1.57 ms |
| `section_aware` | `vector` | 31 | 73.1% | 73.1% | 0.667 | 100.0% | 100.0% | 2.13 ms |
| **`section_aware`** | **`hybrid`** | **31** | **96.2%** | **96.2%** | **0.936** | **100.0%** | **100.0%** | **2.98 ms** |

### Quebra por Tipo de Pergunta (`section_aware`)

| Recuperador | Código Exato R@3 | Código Exato MRR | Semântica R@3 | Semântica MRR | Híbrida R@3 | Híbrida MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 80.0% | 0.750 | 100.0% | 1.000 |
| `vector` | 30.0% | 0.183 | 100.0% | 1.000 | 100.0% | 0.917 |
| **`hybrid`** | **100.0%** | **1.000** | **90.0%** | **0.833** | **100.0%** | **1.000** |

### Auditoria de Bloqueio de Respostas sem Suporte

A verificação determinística (`src/hybrid_rag_eval/verifier.py`) bloqueou **6/6 (100.0%)** dos casos adversariais simulados:

- Frase factual sem citação
- ID de chunk fabricado fora da janela recuperada (classe `ERR-2041`)
- Percentual alucinado (`5,0%` em vez de `1,5%`) anexado a um chunk real
- Prazo em dias alucinado (`60 dias corridos` em vez de `30 dias corridos`) anexado a um chunk real
- Código de cláusula incorreto (`CL-8.9` em vez de `CL-4.2`) anexado a um chunk real
- Afirmação sem lastro anexada a um chunk real

## Decisões de Engenharia e Trade-offs

- **Extração de PDF com rastreabilidade de página e limpeza de ruído:** `pypdf` extrai página a página removendo cabeçalhos/rodapés repetitivos (`Página X de Y`) e preservando `page_start`/`page_end` em cada chunk e citação retornada pela API.
- **Chunking por seção (`section_aware`) vs janela fixa (`fixed_size`):** reconhece tanto títulos Markdown quanto cabeçalhos estruturados de cláusulas em PDF (`CL-4.2 — ...`, `POL-REF-07 — ...`), elevando o `Recall@3` do modo híbrido de **53.8% para 96.2%** (+42.4 p.p.).
- **SQLite FTS5 preparado para português e códigos exatos:** configurado com `unicode61 remove_diacritics 2 tokenchars '-._'` para ignorar divergências de acentuação (`cobrança`/`cobranca`, `cláusula`/`clausula`) sem quebrar códigos com hífen ou ponto.
- **RRF adaptativo por perfil de consulta:** usa fusão equilibrada (`k=60`) em perguntas conceituais/paráfrases e prioriza precisão lexical quando a pergunta cita identificadores explícitos (`CL-4.2`, `ERR-4092`), evitando que ruído vetorial derrube o top-1 exato e elevando o MRR para **0.936**.
- **Verificador determinístico de citações e fatos estritos:** valida tags `[chunk_id]`, existência na janela recuperada e aderência lexical/numérica (incluindo decimais em vírgula `1,5%` e ponto `3.000`), com 100% de bloqueio de alucinações numéricas e 100% de abstenção fora de escopo.
- **Modo local determinístico vs provedores em nuvem:** roda offline em ~2 segundos para CI e avaliadores sem custo de API, mantendo adaptadores REST prontos para **Google Gemini**, **Vertex AI** e **Azure OpenAI** via `.env`.

## Quickstart

### 1. Instalar e rodar testes

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS: source .venv/bin/activate
pip install -e ".[dev]"

ruff check .
pytest -v
```

### 2. Executar o benchmark offline (ou regenerar os PDFs)

```bash
python -m eval.benchmark
# Ou via CLI:
hybrid-rag-eval eval

# Opcional: regenerar os 5 PDFs estilizados em data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Usar a CLI localmente

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "O que a CL-4.2 estabelece sobre juros e multa por atraso?" --mode hybrid
```

### 4. Subir a API FastAPI (local ou Docker)

```bash
uvicorn hybrid_rag_eval.api:app --reload
# Ou com Docker Compose:
docker compose up --build
```

Endpoints disponíveis:
- `GET /health` — contagem de documentos/chunks e provedores ativos
- `POST /ingest` — ingestão JSON de documentos (`section_aware` ou `fixed_size`)
- `POST /ingest/pdf` — upload multipart de arquivo `.pdf` real com extração e indexação imediata
- `POST /query` — consulta (`bm25`, `vector` ou `hybrid`) retornando resposta citada, número da página no PDF e relatório de verificação

### 5. Ativar provedores de nuvem (Gemini / Vertex AI / Azure OpenAI)

Copie `.env.example` para `.env` e configure `EMBEDDING_PROVIDER` e/ou `LLM_PROVIDER`:

```env
# Google Gemini Developer API
EMBEDDING_PROVIDER=gemini
LLM_PROVIDER=gemini
GEMINI_API_KEY=sua-chave

# Google Cloud Vertex AI
EMBEDDING_PROVIDER=vertex_ai
LLM_PROVIDER=vertex_ai
VERTEX_PROJECT_ID=seu-projeto-gcp
VERTEX_LOCATION=us-central1
VERTEX_ACCESS_TOKEN=seu-token-oauth

# Azure OpenAI
EMBEDDING_PROVIDER=azure_openai
LLM_PROVIDER=azure_openai
AZURE_OPENAI_ENDPOINT=https://seu-recurso.openai.azure.com
AZURE_OPENAI_API_KEY=sua-chave
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o-mini
```

## Estrutura do Projeto

```text
hybrid-rag-eval/
├── .github/workflows/ci.yml       # ruff + pytest + smoke check do benchmark
├── data/corpus/                   # 5 PDFs corporativos estilizados em português
├── scripts/generate_corpus_pdfs.py# gerador reproduzível dos PDFs via ReportLab
├── eval/                          # dataset de 32 perguntas PT-BR + runner + relatórios
├── src/hybrid_rag_eval/           # extrator PDF, chunking, SQLite FTS5/vetorial, RRF, provedores, verificador, API, CLI
├── tests/                         # testes unitários e de integração (sem custo de API)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                      # Português (principal)
└── README.en.md                   # Versão espelho em inglês
```
