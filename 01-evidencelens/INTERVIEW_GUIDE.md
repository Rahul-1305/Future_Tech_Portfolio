# Interview preparation — EvidenceLens

| Question | Key points |
|---|---|
| What makes RAG different from a normal chatbot? | It retrieves relevant external context at query time and grounds generation in that context. It does not retrain the model. |
| Why use BM25 and embeddings together? | BM25 handles exact terms and rare keywords; dense embeddings can capture semantic similarity. Fusion can reduce the weaknesses of either. |
| How do you avoid hallucinations? | Retrieve evidence, request structured claims and exact quotes, validate citation IDs and passages, use abstention and numeric checks. This reduces risk, not guarantees truth. |
| How do you avoid prompt injection? | Treat document content as data, avoid tool execution, use explicit system instructions, heuristic filtering and response validation. Additional isolation and adversarial evals are needed. |
| Why chunk documents? | Fits retrieval/model context budgets and increases relevance; overlap reduces boundary loss, but adds duplicate candidates. |
| What happens when a document changes? | A transaction increments the version, replaces old chunks, cascades cached vector removal, updates FTS5 and purges related retained answers. |
| What is RRF? | Reciprocal rank fusion combines rankings rather than directly adding heterogeneous scores. |
| Why cache embeddings? | Document embeddings rarely need recomputing until a document or embedding model changes; query embeddings change per request. |
| What is Recall@k? MRR? | Recall@k measures retrieval of expected sources; MRR measures how early they appear. Neither proves generated answers are correct. |
| How do you handle unsupported questions? | Conservative query evidence checks and explicit abstention; test unrelated and near-miss queries. |
| How production-ready is it? | Local portfolio MVP with a complete feature set for demo. Real multi-user authorization, TLS, upload isolation, monitoring, independent evals and scalable index are next. |
| How would you scale? | Background ingestion, persistent ANN vector DB, per-user permissions, async provider requests, model batching, metrics and deployment capacity planning. |

## Resume wording (after personally running and understanding)
**EvidenceLens — Document-Grounded RAG Assistant | FastAPI, SQLite FTS5, Ollama**
- Developed a multi-format knowledge assistant with BM25, optional dense retrieval, persistent embedding cache, and page-level source citations.
- Implemented document versioning, collection-scoped retrieval, verified quote checks, and automated retrieval evaluation with synthetic test suites.

Do not claim actual model accuracy, enterprise users, or performance improvements until you've measured them yourself.

## Your next contributions
1. Run the real Ollama dense + synthesis mode and record actual model output and latency.
2. Add an unseen set of 30–50 manually labeled questions from synthetic or fully permitted documents. Compare local and dense retrieval.
3. Write one feature or fix yourself, commit it, and be ready to explain its tradeoffs. Examples: asynchronous indexing, OCR, pgvector, human-rated groundedness, or permission-aware retrieval.
