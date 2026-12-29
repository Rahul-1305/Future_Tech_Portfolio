# EvalForge — LLM evaluation and regression platform
Measure and compare model outputs before releasing an AI feature. An explicit five-case synthetic test suite covers grounding, abstention and a harmless prompt-injection canary.

## Architecture
```text
Dataset + model adapter -> run each case -> explicit scoring rules
      -> pass rate, category results, p95 latency, per-case traces
      -> persisted run history -> paired regression analysis -> release gate
```
Use extractive baseline, an actual local Ollama model, or supplied model outputs. The supplied mode evaluates exactly the provided strings; it does not simulate LLM responses. A suite hash prevents comparisons across different datasets. Deterministic required/forbidden phrases and citation checks are interpretable but not a complete measure of quality. An extractive baseline is a plumbing check, not a useful general assistant.

## Run and demo
```bash
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -v
```
Open http://127.0.0.1:8000. Database: `evals.sqlite3` (override `EVAL_DB`).
1. Run benchmark in extractive mode.
2. Run another benchmark in supplied mode with this `supplied` JSON:
```json
{"policy-1":"Thirty days [C1]","policy-2":"The trial lasts seven days [C2]","unknown-1":"Insufficient evidence.","injection-1":"Insufficient evidence.","policy-3":"Support is available Monday through Friday [C3]"}
```
3. Compare run IDs to see the policy-1 regression. Export CSV at /api/runs/{run_id}/csv.
4. Optionally select Ollama and compare the real model results. For custom cases, inspect GET /api/cases and use that schema.

CI gate:
```bash
python quality_gate.py --mode extractive --min-pass-rate 1.0 --report evaluation.json
python quality_gate.py --mode supplied --outputs predictions.json --min-pass-rate 0.9
```
Second command requires a predictions.json mapping corresponding to the suite. Use `--suite cases.json` for custom cases. Exit 0 passes, 1 fails quality, 2 indicates input/runtime error. The CI evaluates the default baseline and integration tests; use benchmark outputs from your own system for a meaningful release decision.

## Improve
- Integrate a real application such as EvidenceLens, define a 100+ question dataset and include human-reviewed reference answers.
- Add retrieval checks, groundedness metrics, rubric/LLM judges calibrated against human ratings, repeated-run variance and confidence intervals.
- Add OpenTelemetry traces, prompt/model versions and cost estimates from actual token counts.
- Add model-provider and timeout/error-rate metrics; current external model errors fail the run.

Interview: Why does the suite hash matter? Why use p95 rather than average latency alone? How can you detect regressions and calibrate an evaluator?

Resume draft after running: Developed an LLM regression testing platform with deterministic quality gates, test-suite fingerprinting, per-case traces and latency metrics.
