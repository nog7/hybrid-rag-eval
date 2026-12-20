<div align="center">

**Português** · [English](README.en.md)

# `hybrid-rag-eval`

**RAG híbrido com verificação determinística de citações por frase e avaliação offline.**  
<sub>SQLite FTS5 BM25 · Busca Vetorial · Reciprocal Rank Fusion Adaptativo · PDF Multipágina · FastAPI</sub>

<br/>

[![CI](https://img.shields.io/github/actions/workflow/status/nog7/hybrid-rag-eval/ci.yml?branch=main&style=flat-square&label=CI&color=0F766E)](https://github.com/nog7/hybrid-rag-eval/actions)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1E293B?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-0F766E?style=flat-square&logo=fastapi&logoColor=white)
![Zero-Key Offline Mode](https://img.shields.io/badge/Modo%20Offline-Zero%20API%20Key-334155?style=flat-square)
![License MIT](https://img.shields.io/badge/License-MIT-475569?style=flat-square)

<br/>

[Arquitetura](#arquitetura) · [Resultados Medidos](#resultados-da-avaliação) · [Saída Real](#exemplo-real-de-execução) · [Decisões Técnicas](#decisões-de-engenharia-e-trade-offs) · [Quickstart](#quickstart)

</div>

---

### Resumo dos Resultados (`eval/` · 14 docs · 40 perguntas PT-BR)

| Recall@3 (`section_aware` + `hybrid`) | MRR | Citações Válidas | Bloqueio Adversarial | Latência Média |
| :---: | :---: | :---: | :---: | :---: |
| **`94.1%`** <sub>(+29.4 p.p. vs fixed)</sub> | **`0.919`** <sub>(vs 0.837 BM25)</sub> | **`100.0%`** <sub>(verificado por frase)</sub> | **`6 / 6`** <sub>(100% bloqueado)</sub> | **`4.20 ms`** <sub>(local/offline)</sub> |

---

## Por que RAG ingênuo falha em produção

> [!IMPORTANT]
> **Tese central — Avaliado antes de entrar em uso:** nenhum componente de recuperação ou geração entra em produção sem benchmark offline reproduzível (`eval/`), verificação determinística de citações e testes automatizados no CI.

| Falha comum em RAG ingênuo | Impacto real no varejo | Como este projeto resolve |
| :--- | :--- | :--- |
| **Busca apenas vetorial** | Erra códigos exatos (`PDV-504`, `NFE-902`, `WMS-318`, `CL-5.4`) | **SQLite FTS5 BM25** com tokenizador `tokenchars '-._'` |
| **Busca apenas lexical (BM25)** | Perde perguntas coloquiais sem jargão interno (*"almoço e hotel"* vs *"alimentação e hospedagem"*) | **Fusão Híbrida (RRF adaptativo)** somando sinal semântico + lexical |
| **Chunking de tamanho fixo** | Corta cláusulas, tabelas e rodapés de PDFs multipágina ao meio | **`section_aware` multi-layout** com mapa exato de páginas (`page_start`/`page_end`) |
| **Geração sem auditoria** | Inventa IDs de chunks ou altera prazos/valores numéricos | **Verificador determinístico** de IDs, fatos numéricos e abstenção segura |

---

## Exemplo Real de Execução

Consultas executadas diretamente via CLI sobre os **14 documentos da rede fictícia _Lojas Aurora Varejo S.A._** (sem chave de API):

**1. Pergunta coloquial (sem repetir palavras-chave do documento — página 2 do PDF de RH):**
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

**2. Código operacional exato de PDV (página 1 do Manual de Operações de Loja):**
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

## Arquitetura

```mermaid
flowchart LR
    classDef source fill:#0F172A,stroke:#38BDF8,stroke-width:1.5px,color:#F8FAFC
    classDef index fill:#1E293B,stroke:#94A3B8,stroke-width:1.2px,color:#F8FAFC
    classDef core fill:#0F4C5C,stroke:#2DD4BF,stroke-width:1.8px,color:#F8FAFC
    classDef guard fill:#312E81,stroke:#818CF8,stroke-width:1.5px,color:#F8FAFC
    classDef eval fill:#334155,stroke:#CBD5E1,stroke-dasharray:4 4,color:#F8FAFC

    Docs["Lojas Aurora Varejo S.A.<br/>10 PDFs multipágina + 2 MD + 2 TXT"]:::source --> Extract["Extração Multi-Formato<br/>pypdf + mapa de páginas"]:::index
    Extract --> Chunk["Chunking Comparável<br/>fixed_size vs section_aware"]:::index
    Chunk --> FTS["SQLite FTS5<br/>BM25 + remove_diacritics"]:::index
    Chunk --> Vec["SQLite Float32<br/>Busca Vetorial Cosseno"]:::index

    Query["Pergunta do Usuário"]:::source --> FTS
    Query --> Emb["Embeddings<br/>local / Gemini / Vertex / Azure"]:::index
    Emb --> Vec

    FTS --> RRF["Reciprocal Rank Fusion<br/>Adaptativo (RRF)"]:::core
    Vec --> RRF
    RRF --> Gen["Gerador com Lastro<br/>[chunk_id] por frase"]:::core
    Gen --> Ver["Verificador Determinístico<br/>IDs + fatos numéricos"]:::guard
    Ver --> API["FastAPI & CLI<br/>Resposta + Página PDF + Auditoria"]:::source

    Eval["Suíte Offline (eval/)<br/>40 perguntas + 6 casos adversariais"]:::eval -.-> RRF
    Eval -.-> Ver
```

---

## Resultados da Avaliação

Benchmark reproduzível via `python -m eval.benchmark` sobre **14 documentos heterogêneos** (62–85 chunks) e **40 perguntas em português** (`eval/dataset.json`: 12 códigos exatos, 14 paráfrases coloquiais sem jargão interno, 8 híbridas e 6 fora de escopo).

### Matriz Geral (`Chunking × Recuperador`)

| Chunking | Recuperador | Chunks | Recall@3 | Recall@5 | MRR | Citação Válida | Abstenção | Latência |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `fixed_size` | `bm25` | 85 | `67.7%` | `67.7%` | `0.569` | `100.0%` | `83.3%` | `1.98 ms` |
| `fixed_size` | `vector` | 85 | `44.1%` | `55.9%` | `0.384` | `100.0%` | `83.3%` | `4.16 ms` |
| `fixed_size` | `hybrid` | 85 | `64.7%` | `70.6%` | `0.587` | `100.0%` | `83.3%` | `4.87 ms` |
| `section_aware` | `bm25` | 62 | `88.2%` | `94.1%` | `0.837` | `100.0%` | `83.3%` | `1.96 ms` |
| `section_aware` | `vector` | 62 | `58.8%` | `70.6%` | `0.520` | `100.0%` | `83.3%` | `3.00 ms` |
| **`section_aware`** | **`hybrid`** | **62** | **`94.1%`** | **`97.1%`** | **`0.919`** | **`100.0%`** | **`83.3%`** | **`4.20 ms`** |

### Quebra por Perfil de Pergunta (`section_aware`)

| Recuperador | Código Exato (R@3 / MRR) | Paráfrase Coloquial (R@3 / MRR) | Híbrida (R@3 / MRR) |
| :--- | :---: | :---: | :---: |
| `bm25` | `100.0%` / `1.000` | `71.4%` / `0.604` | `100.0%` / `1.000` |
| `vector` | `25.0%` / `0.304` | `71.4%` / `0.538` | `87.5%` / `0.812` |
| **`hybrid`** | **`100.0%` / `1.000`** | **`85.7%` / `0.804`** | **`100.0%` / `1.000`** |

> [!TIP]
> **Sinergia real nas perguntas coloquiais:** sem repetir o jargão interno do varejo, o modo híbrido atingiu **85.7% de Recall@3 e 0.804 de MRR**, superando **ambos** os recuperadores isolados em **+14.3 p.p. de Recall@3** e **+0.200 de MRR**.

<details>
<summary><strong>Auditoria Adversarial de Bloqueio de Alucinações (6/6 bloqueados — clique para expandir)</strong></summary>

<br/>

O verificador determinístico (`src/hybrid_rag_eval/verifier.py`) bloqueou **100% (6/6)** dos cenários simulados de resposta sem suporte:

| Caso Adversarial | Comportamento Esperado | Resultado |
| :--- | :--- | :---: |
| Frase factual sem citação `[chunk_id]` | Bloquear | Bloqueado |
| `chunk_id` fabricado fora da janela recuperada | Bloquear | Bloqueado |
| Prazo alucinado (`45 dias corridos` vs `7 dias corridos`) com citação real | Bloquear | Bloqueado |
| Limite de peso alucinado (`80 kg` vs `30 kg`) com citação real | Bloquear | Bloqueado |
| Código de política alterado (`POL-TRK-99` vs `POL-TRK-01`) com citação real | Bloquear | Bloqueado |
| Afirmação inventada anexada a um chunk real | Bloquear | Bloqueado |

</details>

---

## Caso de Uso: *Lojas Aurora Varejo S.A.*

O corpus simula uma rede brasileira de varejo omnichannel (**42 lojas físicas, e-commerce, marketplace e 3 CDs**: `CD-SP01`, `CD-MG02` e `CD-PE03`), com **14 documentos heterogêneos** e colisões reais de vocabulário (*reembolso de viagem de supervisor* vs *estorno de pedido de cliente*).

<details>
<summary><strong>Catálogo completo dos 14 documentos (10 PDFs multipágina + 2 Markdown + 2 TXT — clique para expandir)</strong></summary>

<br/>

**10 PDFs estilizados multipágina (2 páginas cada · 20 páginas no total):**
1. `01_politica_trocas_devolucoes.pdf` — SAC: arrependimento (`POL-TRK-01`), loja física, móveis sob medida (`LIN-MOVEIS-SOB`) e estornos (`POL-EST-09`).
2. `02_manual_logistica_cds_frete.pdf` — Logística: CDs regionais, corte 14h, frete grátis (`POL-FRT-04`) e Clique e Retire.
3. `03_contrato_transportadoras_2026.pdf` — Jurídico em **Times-Roman sem banner**: OTIF (`CL-3.2`), extravio (`CL-5.4`), POD (`CL-8.1`) e IPCA (`CL-10.3`).
4. `04_manual_operacao_lojas_pdv.pdf` — Lojas Físicas: fundo de troco, sangria, contingência NFC-e (`PDV-504`), rejeição fiscal (`NFE-902`) e inventário Curva A.
5. `05_politica_credito_crediario_pix.pdf` — Financeiro: desconto PIX (`POL-PIX-02`), Cartão Aurora 10x, Crediário Próprio (`POL-CRD-08`) e mesa antifraude.
6. `06_guia_garantia_estendida_assistencia.pdf` — Pós-Venda: troca em balcão de portáteis, Garantia Estendida (`GAR-EST-12M`/`24M`) e reparo em 30 dias.
7. `07_manual_prevencao_perdas_auditoria.pdf` — Prevenção de Perdas: meta de quebra (0,85%), conferência cega (`PER-01`), cancelamento (`PER-02`) e auditoria (`PER-04`).
8. `08_politica_fornecedores_marketplace.pdf` — Marketplace: comissões (`MKT-01`), SLA/quarentena de sellers (`MKT-04`) e verba cooperada.
9. `09_guia_comissoes_metas_rh_lojas.pdf` — RH Varejo: faixas de comissão, escala 6x1 e reembolso de viagens de supervisores.
10. `10_manual_ti_erp_wms_integracoes.pdf` — TI Varejo com blocos JSON/Courier: sincronização de estoque e erros `WMS-318`, `ERP-701`, `API-429`.

**4 fontes em Markdown e texto puro:**
11. `11_clube_aurora_fidelidade.md` — Regulamento de pontos, níveis Bronze/Prata/Ouro e cashback de aniversário.
12. `12_faq_sac_atendimento.md` — FAQ Omnichannel do SAC (endereço pós-NF-e, 3 tentativas de entrega, montagem de móveis).
13. `13_ata_comite_black_friday_2026.txt` — Ata executiva em texto corrido (`DECISÃO 1..4`: code freeze, temporários nos CDs, teto de desconto, sala de guerra).
14. `14_comunicado_fechamento_cd_antigo.txt` — E-mail corporativo (`De:/Para:/Assunto:`) sobre fechamento do `CD-SP00` e migração para `CD-SP01`.

</details>

---

## Decisões de Engenharia e Trade-offs

- **Chunker `section_aware` generalizado para layouts reais:** detecta headings Markdown, cláusulas jurídicas (`CLÁUSULA 3ª (CL-3.2)`), políticas numeradas (`1. ...`), códigos (`PDV-504`, `PER-01`), atas (`DECISÃO N`) e e-mails (`Assunto:`), elevando o `Recall@3` de **64.7% para 94.1%** (+29.4 p.p.).
- **Extração de PDF multipágina com página na citação:** `pypdf` extrai página a página limpando cabeçalhos/rodapés repetitivos (`Página X de Y`) e preserva `page_start`/`page_end` em cada chunk e resposta da API.
- **SQLite FTS5 adaptado para PT-BR + códigos exatos:** `unicode61 remove_diacritics 2 tokenchars '-._'` ignora acentuação (`cobrança`/`cobranca`) sem quebrar códigos hifenizados ou com ponto.
- **RRF adaptativo por perfil de consulta:** aplica fusão equilibrada (`k=60`) em perguntas conceituais e reforça precisão lexical quando há códigos explícitos (`PDV-504`, `CL-5.4`), preservando 100% do top-1 exato sem sacrificar paráfrases.
- **Verificador determinístico de citações e fatos estritos:** trata abreviações jurídicas (`Art. 49`, `S.A.`) e decimais em vírgula (`1,5%`, `96,5%`), validando IDs citados e aderência numérica/lexical.
- **Modo offline determinístico vs nuvem:** roda `pytest`, CI e benchmark em ~3s sem chave paga; adaptadores REST para **Google Gemini**, **Vertex AI** e **Azure OpenAI** entram via `.env`.

---

## Quickstart

### 1. Instalar, validar e rodar o benchmark (menos de 2 min)

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS: source .venv/bin/activate
pip install -e ".[dev]"

ruff check .
pytest -v
python -m eval.benchmark
```

### 2. Usar via CLI ou API FastAPI

```bash
# Ingestão e consulta via CLI
hybrid-rag-eval ingest --corpus data/corpus --strategy section_aware --reset
hybrid-rag-eval query "Em quantas horas um pedido Clique e Retire fica pronto na filial?" --mode hybrid

# API HTTP (local ou Docker)
uvicorn hybrid_rag_eval.api:app --reload
# ou: docker compose up --build
```

| Endpoint | Método | Função |
| :--- | :---: | :--- |
| `/health` | `GET` | Contagem de documentos/chunks indexados e provedores ativos |
| `/ingest` | `POST` | Ingestão JSON com seleção de chunking (`section_aware` / `fixed_size`) |
| `/ingest/pdf` | `POST` | Upload multipart de `.pdf` real com extração e rastreamento de páginas |
| `/query` | `POST` | Busca (`bm25` / `vector` / `hybrid`), resposta citada com página PDF e auditoria |

<details>
<summary><strong>Configurar provedores de nuvem (Gemini / Vertex AI / Azure OpenAI) e estrutura de pastas</strong></summary>

<br/>

Copie `.env.example` para `.env` e defina `EMBEDDING_PROVIDER` e/ou `LLM_PROVIDER`:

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

</details>

---

<div align="center">
<sub><strong>Euller Nogueira</strong> · AI Engineer · Pilar 01 — IA Generativa, RAG & Avaliação Offline · <a href="https://github.com/nog7">github.com/nog7</a></sub>
</div>
