**Português** | [English](README.en.md)

# hybrid-rag-eval

RAG híbrido (**SQLite FTS5 BM25 + busca vetorial + Reciprocal Rank Fusion**) com verificação determinística de citações por frase e suíte de avaliação offline.

## Problema e por que RAG ingênuo falha

1. **Busca apenas vetorial erra identificadores exatos:** embeddings densos perdem precisão em números de cláusulas (`CL-4.2`), códigos de política (`POL-REF-07`), níveis de SLA (`SLA-T1`) e códigos de erro de API (`ERR-4092`).
2. **Chunking de tamanho fixo quebra cláusulas lógicas:** janelas deslizantes de caracteres separam títulos de regras numéricas e exceções, derrubando o recall mesmo com o documento correto indexado.
3. **Geração sem lastro verificável vaza alucinações:** sem validação determinística pós-geração, LLMs inventam IDs de chunks, alteram percentuais/prazos ou respondem perguntas fora do escopo em vez de se abster.

## Arquitetura

```mermaid
flowchart LR
    Docs["Corpus Corporativo<br/>(MSA, Cobrança, SLA, DPA, API)"] --> Chunk["Chunking<br/>fixed_size vs section_aware"]
    Chunk --> FTS["SQLite FTS5<br/>Índice Lexical BM25"]
    Chunk --> Vec["SQLite Float32<br/>Índice Vetorial Cosseno"]

    Query["Pergunta do Usuário"] --> FTS
    Query --> Emb["Provedor de Embeddings<br/>local / Gemini / Vertex AI / Azure OpenAI"]
    Emb --> Vec

    FTS --> RRF["Reciprocal Rank Fusion<br/>(RRF, k=60)"]
    Vec --> RRF
    RRF --> Gen["Gerador com Lastro<br/>Citação [chunk_id] obrigatória por frase"]
    Gen --> Ver["Verificador de Citações e Fatos<br/>IDs válidos + guarda lexical/numérica"]
    Ver --> API["FastAPI (/query) & CLI<br/>Resposta + Citações + Relatório"]

    Eval["Suíte Offline (eval/)<br/>32 perguntas + 6 casos adversariais"] -.-> RRF
    Eval -.-> Ver
```

## Resultados da Avaliação

Medidos localmente com `python -m eval.benchmark` sobre o corpus sintético de 5 documentos corporativos e o conjunto de referência de 32 perguntas (`eval/dataset.json`: 10 códigos exatos, 10 paráfrases semânticas, 6 híbridas e 6 fora de escopo/sem resposta), além de 6 casos adversariais de alucinação.

### Matriz Geral de Recuperação e Lastro

| Chunking | Recuperador | Chunks | Recall@3 | Recall@5 | MRR | Citação Válida | Acurácia de Abstenção | Latência Média |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 29 | 50.0% | 50.0% | 0.455 | 100.0% | 83.3% | 0.95 ms |
| `fixed_size` | `vector` | 29 | 42.3% | 50.0% | 0.404 | 100.0% | 83.3% | 1.68 ms |
| `fixed_size` | `hybrid` | 29 | 57.7% | 65.4% | 0.511 | 100.0% | 83.3% | 2.08 ms |
| `section_aware` | `bm25` | 26 | 73.1% | 80.8% | 0.712 | 100.0% | 100.0% | 0.61 ms |
| `section_aware` | `vector` | 26 | 61.5% | 69.2% | 0.551 | 100.0% | 83.3% | 1.39 ms |
| **`section_aware`** | **`hybrid`** | **26** | **92.3%** | **96.2%** | **0.760** | **100.0%** | **83.3%** | **1.77 ms** |

### Quebra por Tipo de Pergunta (`section_aware`)

| Recuperador | Código Exato R@3 | Código Exato MRR | Semântica R@3 | Semântica MRR | Híbrida R@3 | Híbrida MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.950 | 30.0% | 0.300 | 100.0% | 1.000 |
| `vector` | 20.0% | 0.125 | 80.0% | 0.708 | 100.0% | 1.000 |
| `hybrid` | 100.0% | 0.900 | 80.0% | 0.475 | 100.0% | 1.000 |

### Auditoria de Bloqueio de Respostas sem Suporte

A verificação determinística (`src/hybrid_rag_eval/verifier.py`) bloqueou **6/6 (100.0%)** dos casos adversariais simulados:

- Frase factual sem citação
- ID de chunk fabricado fora da janela recuperada (classe `ERR-2041`)
- Percentual alterado (`5.0%` em vez de `1.5%`) anexado a um chunk real
- Prazo em dias alterado (`60 calendar days` em vez de `30 calendar days`) anexado a um chunk real
- Código de cláusula incorreto (`CL-8.9` em vez de `CL-4.2`) anexado a um chunk real
- Afirmação sem relação com o texto anexada a um chunk real

## Decisões de Engenharia e Trade-offs

- **Chunking por seção (`section_aware`) vs janela fixa (`fixed_size`):** preservar a hierarquia de títulos Markdown elevou o `Recall@3` do modo híbrido de **57.7% para 92.3%** (+34.6 p.p.), mantendo identificadores de cláusula junto às suas regras numéricas. Trade-off: depende de documentos estruturados (com fallback seguro quando não há headings).
- **Tokenizador customizado no SQLite FTS5 para códigos exatos:** configurado com `unicode61 tokenchars '-._'` e consultas `OR` com escape seguro para indexar `CL-4.2`, `POL-REF-07` e `ERR-4092` como tokens atômicos sem acionar o operador de negação `-` do FTS5.
- **Fusão independente de escala (RRF):** scores de BM25 (não limitados) e similaridade de cosseno (`[-1, 1]`) não são diretamente somáveis; o Reciprocal Rank Fusion (`k=60`) combina ambos os rankings sem precisar calibrar pesos por corpus, preservando a rastreabilidade (`bm25_rank`, `vector_rank`).
- **Verificador determinístico de citações e fatos estritos:** cada frase gerada é verificada quanto à presença de tags `[chunk_id]`, existência do ID no contexto recuperado e aderência lexical/numérica (números, percentuais e códigos citados na resposta precisam constar no trecho referenciado).
- **Modo local determinístico vs provedores em nuvem:** roda por padrão com embedder e gerador determinísticos locais para que `pytest`, CI e avaliadores executem em menos de 2 segundos sem custo de API. Adaptadores de produção para **Google Gemini**, **Vertex AI** e **Azure OpenAI** entram via variáveis de ambiente sem alterar código (REST via `httpx`, validados em testes unitários com `httpx.MockTransport`).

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

### 2. Executar o benchmark offline

```bash
python -m eval.benchmark
# Ou via CLI:
hybrid-rag-eval eval
```

Gera os relatórios atualizados em `eval/report.md` e `eval/report.json`.

### 3. Usar a CLI localmente

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "What does CL-4.2 specify about late fees?" --mode hybrid
```

### 4. Subir a API FastAPI (local ou Docker)

```bash
uvicorn hybrid_rag_eval.api:app --reload
# Ou com Docker Compose:
docker compose up --build
```

Endpoints disponíveis:
- `GET /health` — contagem de documentos/chunks e provedores ativos
- `POST /ingest` — aplica chunking (`section_aware` ou `fixed_size`), gera embeddings e indexa documentos
- `POST /query` — recupera (`bm25`, `vector` ou `hybrid`), gera resposta com citações e retorna relatório de verificação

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
├── .github/workflows/ci.yml   # ruff + pytest + smoke check do benchmark
├── data/corpus/               # 5 documentos corporativos sintéticos em Markdown
├── eval/                      # dataset de 32 perguntas + runner + relatórios
├── src/hybrid_rag_eval/       # chunking, SQLite FTS5/vetorial, RRF, provedores, verificador, API, CLI
├── tests/                     # testes unitários e de integração (sem custo de API)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md                  # Português (principal)
└── README.en.md               # Versão espelho em inglês
```
