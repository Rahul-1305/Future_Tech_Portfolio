# OpsAgent — MCP-connected incident workflow
A governed AI-assisted operations workflow that proposes a resolution step and keeps changes under explicit human authorization.

## Architecture
```text
Web client -> FastAPI orchestrator -> official MCP stdio client
    -> separate MCP server -> incident lookup + runbook (read-only)
    -> rules planner OR optional Ollama JSON planner
    -> policy validation -> persisted pending proposal
    -> separate approve/reject API -> transactional status change + audit log
```
The worker discovers and calls real MCP tools. The model receives the tool evidence but cannot invoke write tools; it proposes one allowlisted action. P1 escalation is enforced in code. Approval is a separate state transition; repeated decisions are idempotent. This is a bounded workflow, not an unconstrained autonomous agent.

## Run
```bash
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -v
```
Open http://127.0.0.1:8000. Database: `ops.sqlite3` (override `OPS_DB`).
1. Seed the incident queue.
2. Triage INC-101 in rules mode; confirm MCP tools were discovered, proposal is pending and incident is still open.
3. Copy the proposal ID into Approve or reject proposal. Approve it, then view incident and audit history.
4. Retry the same decision; verify no second mutation. Reject another proposal and check its incident remains open.
5. Optional: run Ollama, pull qwen2.5:3b and select ollama mode. A local model proposes a plan subject to the same allowlist.
The MCP server may also be run separately as a stdio server: `python mcp_server.py`. It is intended for an MCP client, not direct terminal interaction.

## Improve
- Introduce authenticated approver identity and role-aware permissions, ownership constraints, proposal expiration and signed audit trails.
- Measure tool call success, time to triage and approval rejection using synthetic cases.
- Use real monitored tool-selection loops with bounded calls/timeouts, not unrestricted actions.
- Add async tracing, persistent workflow checkpoints and concurrent-request tests.

Security note: approval is a functional gate, **not an authenticated authorization boundary** in this local MVP. It changes only a synthetic database, not actual infrastructure. The MCP tools have read-only interfaces.

Interview: What does MCP standardize? Why separate the planner from execution? What happens if a proposal is approved twice? Where would you enforce access control?

Resume draft after you run it: Implemented an MCP-enabled incident triage workflow with tool discovery, validated action proposals, human approval and idempotent audit-backed state transitions.
