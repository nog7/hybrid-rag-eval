**Português** | [English](README.en.md)

# hybrid-rag-eval

RAG híbrido sobre bases documentais heterogêneas (**SQLite FTS5 BM25 + busca vetorial + Reciprocal Rank Fusion adaptativo**) com suporte a PDFs com layouts distintos, Markdown e texto puro, rastreabilidade de página, verificação determinística de citações por frase e suíte de avaliação offline.

## Problema e por que RAG ingênuo falha

1. **Busca apenas vetorial erra identificadores exatos:** embeddings densos perdem precisão em números de cláusulas (`CL-4.2`), achados de auditoria (`AUD-2026-02`), níveis de SLA (`SLA-T1`) e códigos de erro (`ERR-4092`).
2. **Chunking de tamanho fixo quebra estruturas heterogêneas:** janelas deslizantes de caracteres cortam cláusulas jurídicas, tabelas financeiras, atas de reunião e e-mails no meio, derrubando recall e MRR mesmo quando o documento correto foi indexado.
3. **Colisões de vocabulário e geração sem lastro enganam o usuário:** bases reais misturam assuntos parecidos (ex.: *reembolso de viagem de colaborador* no RH vs *reembolso de assinatura SaaS* no Financeiro). Sem verificação determinística pós-geração, LLMs misturam contextos, inventam IDs de chunks ou alteram valores numéricos.

## Arquitetura

```mermaid
flowchart LR
    Docs["Corpus Heterogêneo (12 docs PT-BR)<br/>8 PDFs distintos + 2 Markdown + 2 TXT"] --> Ingest["Extração Multi-Formato<br/>pypdf (limpeza + mapa de páginas) / MD / TXT"]
    Ingest --> Chunk["Chunking Comparável<br/>fixed_size vs section_aware generalizado"]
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

    Eval["Suíte Offline (eval/)<br/>40 perguntas PT-BR + 6 casos adversariais"] -.-> RRF
    Eval -.-> Ver
```

## Corpus Heterogêneo (12 Documentos em Português)

Para evitar viés de template único, `data/corpus/` reúne **12 documentos de estilos, formatos e domínios distintos** (reproduzíveis via `scripts/generate_corpus_pdfs.py`), incluindo colisões propositais de vocabulário (*reembolso*, *60 dias*, *auditoria*):

**8 PDFs estilizados com layouts e estruturas diferentes:**
- `contrato_msa_2026.pdf` — Contrato jurídico formal em Times-Roman sem banner (`CLÁUSULA 2ª (CL-2.1)` a `CLÁUSULA 11ª`, `§ 1º`, `§ 2º`)
- `politica_reembolso_cobranca.pdf` — Política financeira com seções numeradas (`1.` a `5.`) e tabela de créditos SLA (`POL-CRD-14`)
- `runbook_sla_incidentes.pdf` — Runbook operacional SRE (`SLA-T1`, `SEV-1`, `SEV-2`, `RUN-ESC-04`, `RUN-DR-08`)
- `adendo_lgpd_seguranca.pdf` — Adendo regulatório LGPD/DPA (`DPA-3.2`, `DPA-5.1`, `SEC-KEY-02`, `SEC-RET-09`)
- `manual_operacoes_api.pdf` — Referência técnica de API com blocos JSON/HTTP em Courier (`LIM-BATCH-500`, `ERR-2041` a `ERR-5108`)
- `playbook_comercial_descontos.pdf` — Playbook comercial **sem códigos nos títulos**, com tabela de alçadas de desconto, PoCs e clawback
- `relatorio_auditoria_iso27001.pdf` — Relatório executivo de auditoria interna ISO/IEC 27001 (`AUD-2026-01` a `AUD-2026-04`)
- `guia_beneficios_rh_2026.pdf` — Guia de RH, trabalho híbrido, reembolso de viagens e certificações (colisão real com o termo *reembolso*)

**4 documentos em Markdown e texto puro (sem formatação PDF):**
- `faq_suporte_clientes.md` — Base de conhecimento / FAQ em Markdown (revogação de chave, SSO SAML/OIDC, retenção de logs, burst)
- `catalogo_planos_precos.md` — Catálogo comercial de planos Starter, Growth, Enterprise e add-ons (CMEK e TAM)
- `ata_comite_arquitetura_q1.txt` — Ata de reunião técnica em texto corrido (`DECISÃO 1` a `DECISÃO 3`: PostgreSQL 16, PII Redactor, teto FinOps)
- `comunicado_migracao_v3.txt` — E-mail corporativo em texto puro (`De:`, `Para:`, `Assunto:`) sobre descontinuação da API v2 e header `X-API-Version`

## Resultados da Avaliação

Medidos localmente com `python -m eval.benchmark` sobre todos os **12 documentos** (58–62 chunks) e **40 perguntas** (`eval/dataset.json`: 12 códigos exatos, 14 paráfrases semânticas distribuídas pelos 12 documentos, 8 híbridas e 6 fora de escopo com *near-misses*), além de 6 casos adversariais de alucinação.

### Matriz Geral de Recuperação e Lastro

| Chunking | Recuperador | Chunks | Recall@3 | Recall@5 | MRR | Citação Válida | Acurácia de Abstenção | Latência Média |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 62 | 70.6% | 70.6% | 0.632 | 100.0% | 83.3% | 1.73 ms |
| `fixed_size` | `vector` | 62 | 55.9% | 58.8% | 0.453 | 100.0% | 83.3% | 2.88 ms |
| `fixed_size` | `hybrid` | 62 | 70.6% | 73.5% | 0.654 | 100.0% | 83.3% | 3.87 ms |
| `section_aware` | `bm25` | 58 | 94.1% | 97.1% | 0.899 | 100.0% | 83.3% | 1.30 ms |
| `section_aware` | `vector` | 58 | 67.7% | 73.5% | 0.627 | 100.0% | 83.3% | 2.59 ms |
| **`section_aware`** | **`hybrid`** | **58** | **97.1%** | **100.0%** | **0.909** | **100.0%** | **83.3%** | **3.86 ms** |

### Quebra por Tipo de Pergunta (`section_aware`)

| Recuperador | Código Exato R@3 | Código Exato MRR | Semântica R@3 | Semântica MRR | Híbrida R@3 | Híbrida MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.944 | 85.7% | 0.804 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.153 | 85.7% | 0.857 | 100.0% | 0.938 |
| **`hybrid`** | **100.0%** | **0.944** | **92.9%** | **0.827** | **100.0%** | **1.000** |

### Auditoria de Bloqueio de Respostas sem Suporte

A verificação determinística (`src/hybrid_rag_eval/verifier.py`) bloqueou **6/6 (100.0%)** dos casos adversariais simulados:

- Frase factual sem citação
- ID de chunk fabricado fora da janela recuperada (classe `ERR-2041`)
- Percentual alucinado (`5,0%` em vez de `1,5%`) anexado a um chunk real
- Prazo em dias alucinado (`60 dias corridos` em vez de `30 dias corridos`) anexado a um chunk real
- Código de cláusula incorreto (`CL-8.9` em vez de `CL-4.2`) anexado a um chunk real
- Afirmação sem lastro anexada a um chunk real

## Decisões de Engenharia e Trade-offs

- **Chunker `section_aware` generalizado para layouts reais:** reconhece títulos Markdown (`##`), cláusulas jurídicas brasileiras (`CLÁUSULA 4ª (CL-4.2)`), seções numeradas (`1. Alçadas...`), achados/códigos (`AUD-2026-01`, `ERR-4092`), atas (`DECISÃO 1 — ...`) e e-mails (`Assunto:`), elevando o `Recall@3` do modo híbrido de **70.6% para 97.1%** (+26.5 p.p.) e o `MRR` de **0.654 para 0.909**.
- **Extração de PDF com rastreabilidade de página e limpeza de ruído:** `pypdf` extrai página a página removendo rodapés repetitivos (`Página X de Y`) e preservando `page_start`/`page_end` em cada chunk e citação retornada pela API.
- **SQLite FTS5 preparado para português e códigos exatos:** configurado com `unicode61 remove_diacritics 2 tokenchars '-._'` para normalizar acentos (`cobrança`/`cobranca`) sem quebrar códigos com hífen ou ponto.
- **RRF adaptativo por perfil de consulta:** usa fusão equilibrada (`k=60`) em consultas semânticas — onde o híbrido superou **ambos** os recuperadores isolados (`92.9%` R@3 vs `85.7%` BM25 e `85.7%` vetorial) — e reforça precisão lexical quando há identificadores explícitos (`CL-4.2`, `AUD-2026-02`).
- **Verificador determinístico de citações e fatos estritos:** valida tags `[chunk_id]`, pertinência ao contexto recuperado e aderência lexical/numérica (incluindo decimais PT-BR `1,5%` e milhares `3.000`), com 100% de citações válidas e 100% de bloqueio adversarial.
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

### 2. Executar o benchmark offline (ou regenerar o corpus)

```bash
python -m eval.benchmark
# Ou via CLI:
hybrid-rag-eval eval

# Opcional: regenerar os 12 documentos (8 PDFs + 2 MD + 2 TXT) em data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Usar a CLI localmente

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Qual o teto diário para alimentação e hotel quando um colaborador viaja a trabalho?" --mode hybrid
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
├── .github/workflows/ci.yml        # ruff + pytest + smoke check do benchmark
├── data/corpus/                    # 12 docs PT-BR heterogêneos (8 PDFs distintos + 2 MD + 2 TXT)
├── scripts/generate_corpus_pdfs.py # gerador reproduzível do corpus multi-layout
├── eval/                           # dataset de 40 perguntas PT-BR + runner + relatórios
├── src/hybrid_rag_eval/            # extrator PDF/MD/TXT, chunking, SQLite FTS5/vetorial, RRF, provedores, verificador, API, CLI
├── tests/                          # testes unitários e de integração (sem custo de API)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                       # Português (principal)
└── README.en.md                    # Versão espelho em inglês
```
