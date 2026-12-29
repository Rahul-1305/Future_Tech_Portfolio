# Architecture and technical decisions

## Components

| Component | Responsibility |
|---|---|
| app.py | HTTP API, validation, optional shared-key gate, upload size check, static frontend |
| evidencelens/storage.py | SQLite WAL, foreign-key relationships, FTS5 triggers, document versioning, embedded vectors, history |
| evidencelens/ingestion.py | File extraction, page/heading metadata, size limits, content normalization, overlapping chunks |
| evidencelens/retrieval.py | Sanitized literal FTS queries, BM25 ranking, character cosine similarity, cached dense embeddings, reciprocal rank fusion |
| evidencelens/providers.py | Server-configured Ollama and OpenAI-compatible HTTP adapters; validates response shape |
| evidencelens/answering.py | Conservative extractive ranking, prompt-injection heuristic, model JSON schema, exact quote and numeric checks |
| evidencelens/evaluation.py | Isolated local evaluation against bundled synthetic corpora |
| web/ | Accessible responsive vanilla JS / CSS workspace, no client model secrets |

## Data lifecycle
- A collection contains documents. A document has an integer ID and version; indexing a replacement retains its document ID and increments the version.
- Document sections preserve page or heading. Chunks have stable unique IDs for their lifetime and 140-word windows with 25-word overlap; chunks do not cross PDF page or Markdown section boundaries.
- FTS5 triggers maintain searchable text. The content digest deduplicates identical normalized sections in the same collection.
- Dense vectors are keyed by chunk ID and provider/model configuration fingerprint. A replacement removes old chunks/vectors and reindexes new content atomically.
- History stores a snapshot of returned evidence, links to the source document IDs and is capped at 150 entries per collection. Deleting/replacing a source purges dependent history. The API returns the latest 50 entries.
- SQLite foreign keys and transactions enforce the data lifecycle. Database WAL mode supports concurrent reads, but SQLite is a single-host storage choice. Back up safely with SQLite backup tooling and do not copy only the live main DB while writes are in progress.

## Retrieval algorithm
1. Normalize question into tokens, escape raw FTS syntax, remove common intent words and expand a small set of domain synonyms. FTS5's Porter tokenizer handles inflections.
2. Retrieve BM25-ranked candidates. The local hybrid variant combines scaled BM25 (55%), weighted query concept overlap (30%), and character-trigram cosine similarity (15%); relative rank score is not calibrated confidence.
3. Dense hybrid selects the configured embedding provider, caches corpus vectors in batches, computes query cosine similarity and fuses BM25/dense ranks using reciprocal rank fusion, supplemented by query concept coverage.
4. Deduplicate strongly overlapping chunks before selecting top-k. Unrelated or insufficient evidence is allowed to result in no answer.
5. Extractive mode picks one sentence based on content coverage and frequency/number-intent guards. It uses a conservative within-document concept test and does not pretend to understand all user intent.
6. Generative mode sends a JSON evidence payload to the selected service. Each model claim includes a citation ID and exact quote. The service rejects missing citations, mismatched quotes, obvious prompt-override phrases and digits that are not in the supporting quote. This cannot prove semantic entailment of arbitrary language.

## Why not use a framework?
Direct implementation of retrieval, caching, versioning and evaluation makes engineering behavior visible during interviews. Production extensions could use pgvector/Qdrant for ANN retrieval, document parsing workers, a re-ranker, real SSO/RBAC and OpenTelemetry. The optional adapter uses actual model HTTP calls, not mock outputs in the application. Tests exercise a local deterministic HTTP server so no external model or API key is required in CI.

## Evaluation methodology
- Development: 10 synthetic policy documents, 40 questions (28 answerable, 12 unknown/near-miss/override).
- Transfer: 5 different synthetic documents, 12 questions (8 answerable, 4 near misses).
- Recall@k: fraction of answerable cases where expected source document occurs in top-k.
- MRR@k: mean reciprocal position of the first expected source, with missing sources scored zero.
- Answer accuracy: expected answer phrase appears, with the expected document cited.
- Unknown-question abstention: fraction of unsupported cases yielding abstention.
- Overall pass rate combines answerable and unanswerable checks. Latency is measured locally per request, not under load.
- Both suites were inspected and used during tuning; no independent held-out or production data evaluation was conducted. Extend with unseen files/questions and manual labels for credible generalization.

## Threat model
Local, single-user or shared-key trusted-user workspace, not a hostile public service. Input documents are treated as data, never executed. No arbitrary URL ingestion or shell/tool execution. Model provider endpoints are server-controlled. File extraction bounds reduce risk but do not replace upload sandboxing, especially for malformed PDFs and DOCX archives. Secret keys are never exposed by settings. A shared key scopes the installation, not each collection/user. Source text can still contain malicious instructions; quote validation and heuristic filtering are defense-in-depth, not foolproof protections. Logical deletion does not guarantee data is absent from backups or database pages. Only use authorized data.
