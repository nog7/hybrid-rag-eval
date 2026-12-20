**Português** | [English](README.en.md)

# hybrid-rag-eval

RAG híbrido sobre bases documentais heterogêneas de varejo omnichannel (**SQLite FTS5 BM25 + busca vetorial + Reciprocal Rank Fusion adaptativo**) com 10 PDFs corporativos multipágina, Markdown e texto puro, rastreabilidade de página, verificação determinística de citações por frase e suíte de avaliação offline.

## Problema e por que RAG ingênuo falha

1. **Busca apenas vetorial erra códigos operacionais exatos:** embeddings densos falham em códigos de erro de PDV/WMS (`PDV-504`, `NFE-902`, `WMS-318`), regras comerciais (`POL-TRK-01`, `MKT-04`), cláusulas contratuais (`CL-5.4`) e planos de garantia (`GAR-EST-24M`).
2. **Busca apenas lexical (BM25) erra perguntas coloquiais:** clientes e operadores raramente usam o jargão interno (*"sangria"*, *"Clique e Retire"*, *"quebra operacional"*, *"code freeze"*) — perguntam em linguagem natural do dia a dia.
3. **Chunking de tamanho fixo e geração sem lastro quebram confiança:** janelas deslizantes de caracteres cortam cláusulas, tabelas e avisos de PDFs multipágina ao meio, e sem verificador determinístico o LLM inventa IDs de chunks ou altera prazos/valores.

## Arquitetura

```mermaid
flowchart LR
    Docs["Lojas Aurora Varejo S.A. (14 docs PT-BR)<br/>10 PDFs multipágina (20 págs) + 2 MD + 2 TXT"] --> Ingest["Extração Multi-Formato<br/>pypdf (limpeza + mapa de páginas) / MD / TXT"]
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

## Caso de Uso: Base Documental da *Lojas Aurora Varejo S.A.* (14 Documentos)

O corpus simula a operação omnichannel de uma rede fictícia brasileira de varejo (*Eletrodomésticos, Móveis, Casa & Tecnologia*, 42 lojas físicas, e-commerce, marketplace e 3 Centros de Distribuição: `CD-SP01`, `CD-MG02` e `CD-PE03`), com **14 documentos interconectados** em `data/corpus/` (reproduzíveis via `scripts/generate_corpus_pdfs.py`):

**10 PDFs corporativos estilizados multipágina (2 páginas cada · 20 páginas no total):**
1. `01_politica_trocas_devolucoes.pdf` — SAC: arrependimento online (`POL-TRK-01`), loja física, móveis sob medida (`LIN-MOVEIS-SOB`) e estornos (`POL-EST-09`)
2. `02_manual_logistica_cds_frete.pdf` — Logística: malha de CDs (`CD-SP01`, `CD-MG02`, `CD-PE03`), corte das 14h, frete grátis (`POL-FRT-04`) e Clique e Retire
3. `03_contrato_transportadoras_2026.pdf` — Jurídico em **Times-Roman sem banner**: OTIF (`CL-3.2`), extravio/indenização (`CL-5.4`), POD digital (`CL-8.1`) e IPCA (`CL-10.3`)
4. `04_manual_operacao_lojas_pdv.pdf` — Lojas Físicas: fundo de troco, sangria, contingência NFC-e (`PDV-504`), rejeição fiscal (`NFE-902`) e inventário Curva A
5. `05_politica_credito_crediario_pix.pdf` — Financeiro: desconto PIX (`POL-PIX-02`), Cartão Aurora 10x, Crediário Próprio (`POL-CRD-08`) e mesa antifraude
6. `06_guia_garantia_estendida_assistencia.pdf` — Pós-Venda: troca em balcão de portáteis, Garantia Estendida (`GAR-EST-12M`, `GAR-EST-24M`) e reparo em 30 dias
7. `07_manual_prevencao_perdas_auditoria.pdf` — Prevenção de Perdas: meta de quebra (0,85%), conferência cega (`PER-01`), cancelamento de cupom (`PER-02`) e auditoria (`PER-04`)
8. `08_politica_fornecedores_marketplace.pdf` — Marketplace: comissões (`MKT-01`), SLA/quarentena de sellers (`MKT-04`) e verba cooperada de marketing
9. `09_guia_comissoes_metas_rh_lojas.pdf` — RH Varejo: faixas de comissão, escala 6x1 e reembolso de viagens de supervisores (colisão intencional com *reembolso/estorno*)
10. `10_manual_ti_erp_wms_integracoes.pdf` — TI Varejo com blocos JSON/Courier: sincronização de estoque, erros `WMS-318`, `ERP-701` e `API-429`

**4 fontes operacionais em Markdown e texto puro:**
11. `11_clube_aurora_fidelidade.md` — Regulamento do Clube Aurora (níveis Bronze/Prata/Ouro, pontos, resgate e cashback de aniversário)
12. `12_faq_sac_atendimento.md` — FAQ Omnichannel do SAC (alteração de endereço pós-NF-e, 3 tentativas de entrega, montagem de móveis)
13. `13_ata_comite_black_friday_2026.txt` — Ata executiva em texto corrido (`DECISÃO 1` a `DECISÃO 4`: code freeze, temporários nos CDs, teto de desconto e sala de guerra)
14. `14_comunicado_fechamento_cd_antigo.txt` — E-mail interno (`De:/Para:/Assunto:`) sobre desativação do depósito `CD-SP00` (Guarulhos) e migração para o `CD-SP01`

## Resultados da Avaliação

Medidos localmente com `python -m eval.benchmark` sobre os **14 documentos** (62–85 chunks) e **40 perguntas em português** (`eval/dataset.json`: 12 códigos exatos, 14 paráfrases coloquiais sem repetir jargão interno, 8 híbridas e 6 fora de escopo), além de 6 casos adversariais de alucinação.

### Matriz Geral de Recuperação e Lastro

| Chunking | Recuperador | Chunks | Recall@3 | Recall@5 | MRR | Citação Válida | Acurácia de Abstenção | Latência Média |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 85 | 67.7% | 67.7% | 0.569 | 100.0% | 83.3% | 1.98 ms |
| `fixed_size` | `vector` | 85 | 44.1% | 55.9% | 0.384 | 100.0% | 83.3% | 4.16 ms |
| `fixed_size` | `hybrid` | 85 | 64.7% | 70.6% | 0.587 | 100.0% | 83.3% | 4.87 ms |
| `section_aware` | `bm25` | 62 | 88.2% | 94.1% | 0.837 | 100.0% | 83.3% | 1.96 ms |
| `section_aware` | `vector` | 62 | 58.8% | 70.6% | 0.520 | 100.0% | 83.3% | 3.00 ms |
| **`section_aware`** | **`hybrid`** | **62** | **94.1%** | **97.1%** | **0.919** | **100.0%** | **83.3%** | **4.20 ms** |

### Quebra por Tipo de Pergunta (`section_aware`)

| Recuperador | Código Exato R@3 | Código Exato MRR | Semântica R@3 | Semântica MRR | Híbrida R@3 | Híbrida MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 71.4% | 0.604 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.304 | 71.4% | 0.538 | 87.5% | 0.812 |
| **`hybrid`** | **100.0%** | **1.000** | **85.7%** | **0.804** | **100.0%** | **1.000** |

### Auditoria de Bloqueio de Respostas sem Suporte

A verificação determinística (`src/hybrid_rag_eval/verifier.py`) bloqueou **6/6 (100.0%)** dos casos adversariais simulados:

- Frase factual sem citação
- ID de chunk fabricado fora da janela recuperada
- Prazo alucinado (`45 dias corridos` em vez de `7 dias corridos`) anexado a um chunk real
- Peso alucinado (`80 kg` em vez de `30 kg`) anexado a um chunk real
- Código de diretriz incorreto (`POL-TRK-99` em vez de `POL-TRK-01`) anexado a um chunk real
- Afirmação sem lastro anexada a um chunk real

## Decisões de Engenharia e Trade-offs

- **Chunker `section_aware` generalizado para múltiplos layouts:** reconhece headings Markdown, cláusulas jurídicas brasileiras (`CLÁUSULA 3ª (CL-3.2)`), seções numeradas (`1. ...`), códigos operacionais (`PDV-504`, `PER-01`), atas (`DECISÃO N`) e e-mails (`Assunto:`), elevando o `Recall@3` do modo híbrido de **64.7% para 94.1%** (+29.4 p.p.) e o `MRR` de **0.587 para 0.919**.
- **Sinergia real do modo híbrido em perguntas coloquiais:** nas 14 paráfrases semânticas sem jargão interno, o modo `hybrid` alcançou **85.7% de Recall@3 e 0.804 de MRR**, superando **ambos** os recuperadores isolados (`bm25`: 71.4% / 0.604; `vector`: 71.4% / 0.538).
- **Extração de PDF multipágina com página exata na citação:** `pypdf` extrai página a página limpando cabeçalhos/rodapés repetitivos (`Página X de Y`) e preserva `page_start`/`page_end` (ex.: página 1 vs página 2) em cada chunk e na resposta da API.
- **SQLite FTS5 preparado para português e códigos exatos:** configurado com `unicode61 remove_diacritics 2 tokenchars '-._'` para ignorar acentuação mantendo códigos com hífen e ponto atômicos.
- **Verificador determinístico de citações e abreviações jurídicas:** trata corretamente abreviações como `Art. 49`, `S.A.` e decimais em vírgula (`1,5%`, `96,5%`), garantindo **100% de citações válidas** e **100% de bloqueio adversarial**.
- **Modo local determinístico vs provedores em nuvem:** roda offline em ~3 segundos para CI e avaliadores sem custo de API, mantendo adaptadores REST prontos para **Google Gemini**, **Vertex AI** e **Azure OpenAI** via `.env`.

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

# Opcional: regenerar os 14 documentos (10 PDFs multipágina + 2 MD + 2 TXT) em data/corpus/
python scripts/generate_corpus_pdfs.py
```

### 3. Usar a CLI localmente

```bash
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Em quantas horas um pedido Clique e Retire fica pronto na filial?" --mode hybrid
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
- `POST /ingest/pdf` — upload multipart de arquivo `.pdf` real com extração e rastreamento de páginas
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
├── data/corpus/                    # 14 docs da Lojas Aurora (10 PDFs multipágina + 2 MD + 2 TXT)
├── scripts/generate_corpus_pdfs.py # gerador reproduzível do corpus de varejo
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
