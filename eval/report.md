# Offline Evaluation Report (`hybrid-rag-eval`)

- **Dataset:** 32 queries (26 answerable: 10 exact-code, 10 semantic paraphrase, 6 hybrid; 6 unanswerable out-of-scope)
- **Unsupported-Answer Guard Audit:** 6/6 (100.0%) adversarial unsupported/hallucinated answers blocked deterministically.

## Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 45 | 53.8% | 57.7% | 0.444 | 100.0% | 100.0% | 1.51 ms |
| `fixed_size` | `vector` | 45 | 46.2% | 50.0% | 0.411 | 100.0% | 100.0% | 2.47 ms |
| `fixed_size` | `hybrid` | 45 | 53.8% | 61.5% | 0.498 | 100.0% | 100.0% | 3.21 ms |
| `section_aware` | `bm25` | 31 | 92.3% | 92.3% | 0.904 | 100.0% | 100.0% | 1.56 ms |
| `section_aware` | `vector` | 31 | 73.1% | 73.1% | 0.667 | 100.0% | 100.0% | 2.25 ms |
| `section_aware` | `hybrid` | 31 | 96.2% | 96.2% | 0.936 | 100.0% | 100.0% | 2.92 ms |

## Breakdown by Query Type (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 80.0% | 0.750 | 100.0% | 1.000 |
| `vector` | 30.0% | 0.183 | 100.0% | 1.000 | 100.0% | 0.917 |
| `hybrid` | 100.0% | 1.000 | 90.0% | 0.833 | 100.0% | 1.000 |
