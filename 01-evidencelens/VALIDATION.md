# EvidenceLens 2.0 — validation report
Validated 29 December 2026 using Python 3.12 and the pinned package versions in requirements.txt.

## Test results
**34 of 34 automated tests passed.**
- 23 API/storage/ingestion tests: health and static endpoints, FTS query escaping, collection scope, duplicate content, PDF page provenance, DOCX paragraphs/tables, Markdown headings, UTF-8 text, invalid/scanned/encrypted PDFs, upload size, version replacement, cleanup, history, feedback, prompt-override checks, API key gate and chunk overlap.
- 9 provider-contract tests: real HTTP exchange with a local deterministic test double for Ollama and OpenAI-compatible APIs; cache reuse/invalidation, provider probe, invalid vectors, invalid JSON, fabricated citation, non-verbatim quote and unsupported numeric claim.
- 2 evaluation regression tests: development and transfer synthetic suites.

Additional checks:
- Uvicorn started and served a real HTTP request workflow: frontend HTML/CSS/JS, OpenAPI, example indexing, user question, PDF upload with page-2 source, and evaluation endpoint.
- All HTML IDs were unique; JS direct element-ID references matched the HTML.
- JavaScript syntax passed Node.js check; Python source compiled.
- Benchmark CLI ran and passed its minimum 75% local quality gate.
- Launcher arguments parsed correctly. First-run internet installation was not exercised.
- Reproducible live smoke script is included at scripts/live_smoke.py.

## Evaluation results
The development suite has 40 synthetic cases (28 answerable, 12 unsupported); the separate-corpus transfer suite has 12 (8 answerable, 4 unsupported). Both are included in data/ with machine-readable reports.

| Local retrieval mode | Development overall pass | Transfer overall pass | Recall@5 (both) |
|---|---:|---:|---:|
| BM25 | 40/40 (100%) | 12/12 (100%) | 100% |
| Hybrid local | 40/40 (100%) | 12/12 (100%) | 100% |

Both suites were inspected during development and the routing/abstention heuristics were refined in response to failures. The first challenging development run was 80% overall, with only 50% unknown-question abstention; an initial transfer run was 58.3%. The final values describe **in-sample synthetic regression results only**, not independent generalization or LLM effectiveness. Scoring uses source-title matches, expected answer phrases, citation links and abstention; it does not measure full semantic entailment. See actual per-case results and measured timings in data/evaluation_report.json and data/transfer_report.json.

## Not verified / remaining limitations
- Live language-model generation and learned embedding quality were not run: Ollama and model weights were not installed in the execution environment. Provider contracts were exercised over HTTP against an explicitly synthetic local test server. Actual model quality, GPU/CPU latency and costs depend on selected provider/model.
- Browser visual rendering and browser-click workflows could not be validated because the installed Chromium launcher lacked its executable. Frontend source, DOM IDs, JS syntax, served assets and workflows at the HTTP API layer were validated.
- Docker build, Docker Compose startup, GitHub-hosted CI and Windows first-run dependency installation were not executed.
- A Starlette HTTPX test client deprecation warning appeared; tests succeeded with current pinned packages.
- The project is meant to run locally with synthetic/approved data. Optional single shared API key is not per-user authorization. No public deployment, forensic data erase, OCR, adversarial-proof guardrails, or high-volume performance claims.

Re-run:
```bash
python -m unittest discover -s tests -v
python scripts/live_smoke.py
python benchmark.py --suite both --output benchmark-results.json
node --check web/app.js
```
