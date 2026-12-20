# Offline Evaluation Report (`hybrid-rag-eval`)

- **Dataset:** 40 queries (34 answerable: 12 exact-code, 14 semantic paraphrase, 8 hybrid; 6 unanswerable out-of-scope)
- **Unsupported-Answer Guard Audit:** 6/6 (100.0%) adversarial unsupported/hallucinated answers blocked deterministically.

## Overall Retrieval & Grounding Matrix

| Chunking | Retriever | Chunks | Recall@3 | Recall@5 | MRR | Valid Citation | Abstention Acc. | Avg Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_size` | `bm25` | 85 | 67.7% | 67.7% | 0.569 | 100.0% | 83.3% | 2.02 ms |
| `fixed_size` | `vector` | 85 | 44.1% | 55.9% | 0.384 | 100.0% | 83.3% | 3.94 ms |
| `fixed_size` | `hybrid` | 85 | 64.7% | 70.6% | 0.587 | 100.0% | 83.3% | 5.38 ms |
| `section_aware` | `bm25` | 62 | 88.2% | 94.1% | 0.837 | 100.0% | 83.3% | 2.03 ms |
| `section_aware` | `vector` | 62 | 58.8% | 70.6% | 0.520 | 100.0% | 83.3% | 3.19 ms |
| `section_aware` | `hybrid` | 62 | 94.1% | 97.1% | 0.919 | 100.0% | 83.3% | 4.28 ms |

## Breakdown by Query Type (`section_aware`)

| Retriever | Exact-Code R@3 | Exact-Code MRR | Semantic R@3 | Semantic MRR | Hybrid R@3 | Hybrid MRR |
|---|---:|---:|---:|---:|---:|---:|
| `bm25` | 100.0% | 1.000 | 71.4% | 0.604 | 100.0% | 1.000 |
| `vector` | 25.0% | 0.304 | 71.4% | 0.538 | 87.5% | 0.812 |
| `hybrid` | 100.0% | 1.000 | 85.7% | 0.804 | 100.0% | 1.000 |
