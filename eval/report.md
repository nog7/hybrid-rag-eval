# Offline Evaluation Report (`hybrid-rag-eval`)

- **Dataset:** 32 queries (26 answerable: 10 exact-code, 10 semantic paraphrase, 6 hybrid; 6 unanswerable out-of-scope)
- **Unsupported-Answer Guard Audit:** 6/6 (100.0%) adversarial unsupported/hallucinated answers blocked deterministically.

## Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 29 | 50.0% | 50.0% | 0.455 | 100.0% | 83.3% | 0.63 ms |
| `fixed_size` | `vector` | 29 | 42.3% | 50.0% | 0.404 | 100.0% | 83.3% | 1.28 ms |
| `fixed_size` | `hybrid` | 29 | 57.7% | 65.4% | 0.511 | 100.0% | 83.3% | 1.88 ms |
| `section_aware` | `bm25` | 26 | 73.1% | 80.8% | 0.712 | 100.0% | 100.0% | 0.55 ms |
| `section_aware` | `vector` | 26 | 61.5% | 69.2% | 0.551 | 100.0% | 83.3% | 1.19 ms |
| `section_aware` | `hybrid` | 26 | 92.3% | 96.2% | 0.760 | 100.0% | 83.3% | 1.63 ms |

## Breakdown by Query Type (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.950 | 30.0% | 0.300 | 100.0% | 1.000 |
| `vector` | 20.0% | 0.125 | 80.0% | 0.708 | 100.0% | 1.000 |
| `hybrid` | 100.0% | 0.900 | 80.0% | 0.475 | 100.0% | 1.000 |
