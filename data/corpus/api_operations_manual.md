# API Operations Manual and Error Catalog

## LIM-BATCH-500 Ingestion Throughput and Payload Limits
Specification LIM-BATCH-500 sets the maximum ingestion request size at 500 documents or 15 MB per HTTP POST payload, whichever is reached first. Individual documents exceeding 250,000 characters must be pre-split or uploaded asynchronously via the signed object-storage pipeline.

## ERR-2041 Invalid Citation Reference During Generation
Error code ERR-2041 is emitted when the language model returns a bracketed citation pointing to a chunk ID that was not included in the retrieved context window. The gateway blocks the response, logs a grounding fault metric, and triggers a single deterministic retry with stricter system instructions before falling back to abstention.

## ERR-4092 Idempotency Key Conflict
Error code ERR-4092 (HTTP 409) occurs when a client reuses an X-Idempotency-Key header within 24 hours with a different request payload hash. To resolve ERR-4092, generate a fresh UUIDv4 idempotency key for the modified payload rather than retrying the conflicting key.

## ERR-4290 Tenant Rate Limit Exceeded
Error code ERR-4290 (HTTP 429) indicates that a tenant exceeded its sliding-window quota of 120 query requests per minute on Growth plans or 600 requests per minute on Enterprise plans. Clients must honor the Retry-After response header and apply exponential backoff with full jitter up to 5 retries.

## ERR-5108 Upstream Vector Index Timeout
Error code ERR-5108 (HTTP 504) indicates that semantic vector scoring exceeded the 1,800 millisecond deadline. When degraded-mode fallback is enabled, the retrieval router automatically serves BM25 lexical results with the X-Retrieval-Fallback: bm25 response header so search availability is preserved.
