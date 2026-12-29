# EvidenceLens 2.0
### Source-grounded enterprise knowledge assistant

EvidenceLens turns a collection of PDFs, DOCX documents, Markdown and text into a searchable knowledge workspace. Ask a question, inspect the exact evidence and page numbers, manage document versions, compare retrieval strategies and evaluate results. It runs locally by default without a paid API key, with optional genuine local or configured remote model inference.

---

## Quick start — Windows

1. Extract this ZIP and install **Python 3.12** if necessary: https://www.python.org/downloads/.
2. Double-click **Start_EvidenceLens.bat**. First run creates an isolated virtual environment and installs dependencies using the internet.
3. Open http://127.0.0.1:8001 (the launcher tries to open it automatically).
4. Click **Load example documents**, then choose a question.

Alternative: open a PowerShell terminal inside the extracted folder and run:

```powershell
py -3.12 start.py
```

Use Ctrl+C in the terminal to stop the server. Restart with the same command; your indexed data persists. Change the port with `py -3.12 start.py --port 8002`. On macOS/Linux: `python3.12 start.py`.

Manual setup:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8001
```

**Follow DEMO.md for a complete portfolio demonstration.** The project initially opens in offline extractive mode. Extractive responses are actual verbatim evidence, not LLM outputs.

## Capabilities

- **Document library:** PDF (text-based), DOCX (paragraphs and tables), TXT and Markdown; section/page provenance, overlapping chunks, content deduplication, replacement with version tracking and deletion.
- **Knowledge collections:** select independent corpora; document and question-history queries scoped to the selected collection.
- **Retrieval:** FTS5 BM25 full-text index, a local hybrid character-similarity reranker, and optional dense hybrid search with reciprocal rank fusion and cached embeddings.
- **Grounded LLM answers:** optional Ollama or OpenAI-compatible endpoint; structured claim/citation/exact-quote output is validated against retrieved source text. Invalid citation IDs, incorrect quotes, and obvious unsupported numeric claims are rejected.
- **Question history and feedback:** save or skip persistence, browse recent answers, mark helpful or unhelpful, clear history. Replacing/deleting a document clears saved answers that referenced it.
- **Evaluation:** two synthetic corpora, 52 total cases, comparison of BM25 vs local hybrid, Recall@k, MRR, answer accuracy, abstention, latency and exportable reports.
- **Engineering:** type-validated FastAPI, SQLite WAL/FTS5, API docs, optional bearer-key gate, bounded uploads, tests, Docker, CI and local launcher.

## Enable real LLM + dense embeddings (recommended for AI interviews)

Install [Ollama](https://ollama.com/download), then open another terminal:

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Make sure Ollama is running. Download sizes and speed depend on the models and your hardware. If Ollama is not running, start it using its application or `ollama serve` in another terminal when appropriate. Model names can be changed in `.env`; copy `.env.example` to `.env` and edit.

1. Open **Retrieval settings**.
2. Select **Dense hybrid** and **LLM — grounded synthesis**.
3. Choose Ollama and click **Test selected model provider**.
4. Ask a question again; inspect the model name, tokens, citation IDs and verified source quotes.
5. Repeat the question and inspect cached vs newly created vectors.

First dense search embeds documents in batches; subsequent searches reuse the cache. This implementation stores vectors in SQLite and searches them directly, so the small-corpus approach is intentionally transparent, not equivalent to a production vector DB. Clearing the embedding cache forces a rebuild. When a model tag's weights change, clear the cache even if dimensions are unchanged.

For an optional **OpenAI-compatible API**, copy `.env.example` to `.env` and configure `COMPATIBLE_API_BASE` including the provider's API version path, chat and embedding model names, and key. The endpoint must implement JSON-mode /chat/completions and /embeddings. Restart EvidenceLens, choose that provider and explicitly test it. Unlike the default offline mode, it may transmit your question and source text to the configured third-party endpoint and incur charges. Do not upload private data without permission. API credentials remain server-side. Proxy environment variables are not automatically used by model HTTP requests.

## Tests and evaluation

```powershell
py -3.12 start.py --test
```

Or activate the venv and run:

```bash
python -m unittest discover -s tests -v
python benchmark.py --suite both --output benchmark-results.json
node --check web/app.js
```

The JSON reports in data/ contain measured local benchmark outputs, including each question, expected answer, retrieved rank, result and answer. The development suite and synthetic transfer suite were both used while improving the heuristics; neither is an independently held-out validation set. Both eventually achieved 52/52 passes for each local retrieval mode on the bundled cases. This is **not** an accuracy guarantee on unseen document collections or a measured generative-model score. The dense/LLM adapter contracts are tested using a deterministic HTTP test server; live Ollama/OpenAI-compatible inference still requires an actual configured model.

## Architecture
```text
 Browser workspace
       | FastAPI / JSON / multipart upload
       v
 Ingestion -> extract page / heading -> overlapping chunks -> SQLite + FTS5
                                                              |
 User question -> literal BM25 candidates + local reranking   |
       |       or cached model embeddings + RRF <-------------+
       v
 Extractive passage or structured LLM claims
       |
 Citation ID + exact quote / number consistency check
       v
 Answer / evidence / trace / optional history and feedback
```

Read ARCHITECTURE.md for the details and tradeoffs.

## Container deployment (local)

```bash
docker compose up --build
```

Open http://127.0.0.1:8001. A named volume stores the database. The container's optional Ollama endpoint defaults to host.docker.internal:11434. Host Ollama must allow a connection from the container for model modes to work. Configure DOCKER_OLLAMA_URL when using a different host endpoint. Stop using `docker compose down`. **Do not use `docker compose down -v` unless you intend to delete the saved knowledge base.**

Dockerfile runs a non-root user and exposes a health endpoint. Compose binds to loopback only. Docker build and Compose startup were not available for execution in the development environment.

## API and examples

Interactive API schema: http://127.0.0.1:8001/docs

| Endpoint | Use |
|---|---|
| POST /api/demo | Index ten synthetic policy documents |
| GET /api/collections | List knowledge collections |
| POST /api/collections | Create a collection |
| POST /api/upload | Multipart file ingestion, optional replace_id |
| POST /api/documents | Index text / Markdown |
| GET, PUT, DELETE /api/documents/{id} | Read, version or delete source |
| POST /api/ask | Ask and return claims, sources, diagnostics |
| GET /api/history | List saved questions |
| POST /api/history/{id}/feedback | Mark helpful / not helpful |
| DELETE /api/embeddings | Clear selected collection's cached vectors |
| POST /api/provider-check | Synthetic model connectivity test |
| GET, POST /api/evaluation | Fetch bundled report or rerun evaluation |

Collection-scoped operations take `?cid=default` (or the collection ID); multipart upload takes `cid` as a form field.

Example request:

```bash
curl -X POST http://127.0.0.1:8001/api/demo
curl -X POST http://127.0.0.1:8001/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"How quickly should severity 1 incidents be acknowledged?","retrieval":"hybrid_local","generation":"extractive","top_k":5}'
```

If `EVIDENCE_API_KEY` is configured, pass `Authorization: Bearer YOUR_KEY` to /api routes or unlock the web interface using that key. In API docs, use the Authorize control. Use synthetic data for demos; a shared API key authenticates access to the whole installation, not separate users.

## GitHub publishing

The extracted folder is a complete standalone repository. Create a new empty GitHub repository (for example **evidencelens-rag**) and upload this folder's contents, including .github/workflows/ci.yml. Never upload .env, local_data, or .venv. CI automatically runs tests, checks dashboard JavaScript and saves the benchmark report as an artifact. Git commands:

```bash
git init
git add .
git commit -m "Build EvidenceLens document-grounded RAG workspace"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/evidencelens-rag.git
git push -u origin main
```

Use your real repository URL. Choose a license before making it public. The original project code was authored for this portfolio rather than copied from an existing repository.

## Safety, limitations and scope

This is a finished **local portfolio application**, not a certified production enterprise system. It lacks real per-user authentication/authorization, encryption-at-rest, robust public-upload sandboxing, OCR, malware scanning, distributed retrieval, independent model evaluation and operational SLAs. The optional key protects API routes as a single workspace; collections organize data but are not independent authorization domains. Documents and saved answers are stored locally in plaintext SQLite; logical deletion is not secure forensic erasure. Use only permitted files. Dense search is capped by a 3,000-chunk collection limit. FTS5 corpus-wide ranking statistics may be influenced by other collections, although returned content is scoped.

The local extractive model does not synthesize across multiple passages; it chooses a relevant sentence and may abstain on paraphrases. Quote validation confirms existence and ID linkage, not entailment, and prompt-injection detection is a heuristic rather than a security guarantee. For public deployments add TLS, identity/RBAC, user-scoped authorization, upload sandboxing, rate limits, backups and model/service observability. The default launcher and Compose bind locally. No remote service or GitHub repository has been published on your behalf.

Reference API docs:
- Ollama structured outputs: https://docs.ollama.com/capabilities/structured-outputs
- Ollama API: https://docs.ollama.com/api/
- SQLite FTS5: https://www.sqlite.org/fts5.html

See VALIDATION.md for what was actually exercised.
