# Future-ready engineering portfolio
Five independently runnable projects for a CSE undergraduate with Python, JavaScript and machine-learning experience. Original implementations, using open-source frameworks rather than forked tutorial code.

## Portfolio map
| Repository | Engineering problem | Demonstrated stack |
|---|---|---|
| `01-evidencelens` | Reliable answers from enterprise knowledge | RAG, BM25, vector similarity, optional Ollama, SQLite, FastAPI |
| `02-opsagent` | Governed incident triage and proposed actions | MCP Python SDK, async tools, optional local LLM planning, approvals, audit log |
| `03-evalforge` | Measure AI quality before a release | LLM evaluation, regression gates, security canaries, traces, CSV reports |
| `04-streampulse` | Reliable real-time telemetry analytics | Event streaming, idempotency, event time, durable projections, SSE, optional Kafka |
| `05-securebuild` | Security and dependency checks in the delivery pipeline | DevSecOps, secret scanning, SBOM, CycloneDX, optional OSV, CI exit codes |

All five have REST APIs, API documentation, browser dashboards, automated tests and GitHub Actions workflows. The apps are designed for local learning and demonstration; not hardened public services. No paid API key is required for default workflows. The optional local models and broker require additional setup.

## Quick launch on Windows (recommended)

From the extracted portfolio folder, run **one** of these in PowerShell:

```powershell
py -3.12 start.py 1  # EvidenceLens
py -3.12 start.py 2  # OpsAgent
py -3.12 start.py 3  # EvalForge
py -3.12 start.py 4  # StreamPulse
py -3.12 start.py 5  # SecureBuild
```

The launcher creates an independent virtual environment, installs dependencies on first run and prints the local web address (ports 8001–8005). Use a separate terminal for each concurrent app. First-run installation requires internet. Add `--test` to run its tests instead. On macOS/Linux use `python3.12 start.py 1`.

## Manual first run on Windows
Extract this archive. Install Python 3.12 and open the extracted folder in VS Code. In PowerShell:

```powershell
cd 01-evidencelens
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and follow the project's demo steps. Use Ctrl+C to stop the server. To run tests in a second terminal:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

For another project, switch into its own folder, create its own environment and repeat. Run them simultaneously by choosing different ports. On macOS/Linux, replace the Windows launcher with `python3.12` and the venv executable with `.venv/bin/python`.

Interactive OpenAPI documentation: http://127.0.0.1:8000/docs. Each project can also be built as a container using its Dockerfile; the container is intentionally not a hosted service.

## Local AI mode (optional)
Install [Ollama](https://ollama.com/) and run it locally. Pull a compatible model:

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

The first three projects support `OLLAMA_URL` (default http://127.0.0.1:11434), `OLLAMA_MODEL` (default qwen2.5:3b), and EvidenceLens additionally supports `OLLAMA_EMBED_MODEL` (default nomic-embed-text). Change models with environment variables if needed. These integrations were implemented against the Ollama API, but offline validation did not run real model weights or benchmark model quality.

The default modes are deliberately deterministic:
- EvidenceLens retrieves and quotes evidence without claiming an LLM generated the result.
- OpsAgent uses a rules planner while actually communicating over MCP.
- EvalForge uses an extractive baseline and can also evaluate externally provided outputs.
- StreamPulse uses a durable local log and optional Kafka bridge.
- SecureBuild performs local checks without claiming a live CVE scan; OSV mode is optional.

## Publish on GitHub yourself
Each folder is a separate repository candidate. In a fresh GitHub repository, upload only the corresponding project's source folder contents so its README, tests and GitHub Actions workflow are in the repository root. Use the folder's `.gitignore`. Do not commit model files, private documents, local DBs, keys or personal information.

You can create one repository per project after you're comfortable explaining it. Do not represent a portfolio MVP as a real enterprise deployment or claim user metrics that you have not measured. Keep a record of your improvements and tests.

## Which ones to prioritize
1. EvidenceLens and OpsAgent: strongest AI-engineering story.
2. EvalForge: shows how to test reliability rather than merely call a model.
3. StreamPulse: backend and data-engineering depth.
4. SecureBuild: shows secure engineering and automation practices.

## Build your own contribution
Each individual README includes improvement milestones and interview questions. Implement a few improvements yourself, record actual measurements, and document architecture tradeoffs. That gives you a credible personal story rather than five shallow repository copies.

## Industry context (December 2026)
These choices are directional, not predictions or an assurance of job eligibility. Reports reviewed:
- NIIT / YouGov, India Skills Gap Report 2026: https://www.niit.ai/india/press-release/niit-india-skills-gap-report
- LangChain, State of Agent Engineering: https://www.langchain.com/resources/state-of-agent-engineering
- Stack Overflow, Agentic AI survey: https://stackoverflow.blog/2026/12/24/agents-on-a-leash-agentic-ai-remains-mostly-monitored-at-work/
- Data Security Council of India and SANS, cyber security skilling landscape: https://www.dsci.in/resource/content/indian-cyber-security-skilling-landscape-2025-2026

No claim is made that these are the only valuable skills or that all companies use the same stack.

## Validation and deployment caveats
See VALIDATION.md for checks run. Docker builds, GitHub-hosted workflows, actual Ollama model output, real Kafka broker and live OSV API depend on external services and have not been end-to-end validated here. The apps bind to localhost by default and do not include production authentication, authorization, multitenant isolation, quotas, encryption-at-rest, or operational SLAs. Add these before exposing data or deploying publicly.
