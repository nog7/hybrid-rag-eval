# Offline Evaluation Report (`hybrid-rag-eval`)

- **Dataset:** 40 queries (34 answerable: 12 exact-code, 14 semantic paraphrase, 8 hybrid; 6 unanswerable out-of-scope)
- **Unsupported-Answer Guard Audit:** 6/6 (100.0%) adversarial unsupported/hallucinated answers blocked deterministically.

## Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 62 | 70.6% | 70.6% | 0.632 | 100.0% | 83.3% | 2.13 ms |
| `fixed_size` | `vector` | 62 | 55.9% | 58.8% | 0.453 | 100.0% | 83.3% | 3.53 ms |
| `fixed_size` | `hybrid` | 62 | 70.6% | 73.5% | 0.654 | 100.0% | 83.3% | 4.38 ms |
| `section_aware` | `bm25` | 58 | 94.1% | 97.1% | 0.899 | 100.0% | 83.3% | 1.52 ms |
| `section_aware` | `vector` | 58 | 67.7% | 73.5% | 0.627 | 100.0% | 83.3% | 2.89 ms |
| `section_aware` | `hybrid` | 58 | 97.1% | 100.0% | 0.909 | 100.0% | 83.3% | 3.77 ms |

## Breakdown by Query Type (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 0.944 | 85.7% | 0.804 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.153 | 85.7% | 0.857 | 100.0% | 0.938 |
| `hybrid` | 100.0% | 0.944 | 92.9% | 0.827 | 100.0% | 1.000 |
