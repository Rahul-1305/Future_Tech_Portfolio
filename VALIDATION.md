# Validation report
Validated with Python 3.12 and the installed package versions used in requirements.txt, on 29 December 2026.

## Automated checks
| Project | Unit/API tests passed | Coverage examples |
|---|---:|---|
| EvidenceLens | 4 | duplicate ingestion, extractive answers, no-evidence handling, mocked embedding/invalid model citations |
| OpsAgent | 4 | real MCP discovery and read calls over stdio, human approval/rejection, retry safety, mocked model policy enforcement |
| EvalForge | 4 | benchmark, regression detection, CSV export, synthetic security canary, mocked model trace |
| StreamPulse | 4 | durable idempotency, conflicting duplicates, replay, late events, mock Kafka commit order |
| SecureBuild | 5 | finding redaction, SBOM, npm inventory, CLI exit status, mocked OSV gate |
| **Total** | **21/21** | All passed |

Also verified:
- All five dashboard HTML endpoints and OpenAPI schema endpoints return HTTP 200.
- JavaScript syntax of all six dashboard pages passed Node.js syntax checks.
- EvalForge's command-line baseline quality gate exited successfully (synthetic baseline only).
- The launcher parses its help arguments successfully.

## Limitations
- A visual/browser end-to-end run was attempted but the Chromium executable was unavailable. Browser interaction and visual rendering are therefore not verified; JavaScript syntax and API workflows are verified.
- Ollama chat and embedding integrations, Kafka broker connectivity, online OSV lookup, Docker builds, GitHub-hosted CI and fresh dependency installation were not exercised. Selected external adapter behaviors were tested with mocks.
- No claims about real-model quality, real-user adoption, security certification, high-volume performance or hiring outcomes are made.
- Local project MVPs do not implement production authentication or authorization. Run on localhost, use synthetic/approved data and do not expose these services on the public internet as-is.
- The tested FastAPI/Starlette HTTPX test client and MCP/Pydantic settings emitted dependency warnings, but tests completed successfully.
