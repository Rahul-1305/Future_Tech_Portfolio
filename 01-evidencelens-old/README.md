# EvidenceLens — Source-grounded enterprise knowledge assistant
A retrieval-first assistant that indexes internal policies and returns an answer with inspectable evidence and citation identifiers. A local extractive mode makes demos reproducible; an optional Ollama mode adds genuine embedding-based retrieval and LLM generation.

## Architecture
```text
Text documents -> overlapping chunks -> SQLite (content + source title + ID)
    Question -> BM25 + character-vector similarity OR BM25 + Ollama embeddings
              -> top ranked chunks -> extractive answer OR Ollama generation
              -> citation ID validation -> answer + evidence + latency
```
BM25 normalizes term frequency with document length and rarity; cosine similarity supplements lexical scores. Hybrid mode uses dense embeddings from a configured local model; it is semantic search, not a full-scale vector database. Citation IDs refer to retrieved chunks, not external URLs. Citation validation checks existence, not semantic entailment.

## Run
Python 3.12:
```bash
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -v
```
Open http://127.0.0.1:8000. In a second terminal, use the test command. Data is persisted in `evidence.sqlite3` (override `EVIDENCE_DB`).
1. Index sample documents.
2. Ask the default question; expect the 15-minute incident acknowledgement policy.
3. Ask an unrelated question; verify the abstention response.
4. Index your own synthetic engineering policy and ask about it.
5. Optionally install Ollama and pull `qwen2.5:3b` and `nomic-embed-text`. Select hybrid retrieval and ollama generation. The server returns an explicit failure if the local model is unavailable or citation references are invalid.

API: POST /api/documents, POST /api/demo, POST /api/ask, GET /api/chunks and /docs.

## Learn and improve
- Add PDF ingestion with page metadata, document deletion/versioning, cached embeddings and a vector DB such as pgvector or Qdrant.
- Build a held-out question/source dataset; measure Recall@k and grounded-answer accuracy with manual labels.
- Add reranking and compare against BM25; tune the abstention threshold on held-out data.
- Add authentication, access-scoped retrieval, rate limiting, prompt-injection tests, and an entailment check.
- Existing hybrid mode embeds the corpus at query time and is suited only to small data volumes.

Interview: How does chunk overlap affect retrieval? What is the difference between semantic retrieval and BM25? Why are citations not proof of factual grounding? How would you evaluate recall?

Resume draft **after running and understanding**: Implemented a source-grounded knowledge assistant using hybrid retrieval, chunk-level citations and optional local LLM generation, with FastAPI endpoints and regression tests. Add numerical results only after measuring them.
