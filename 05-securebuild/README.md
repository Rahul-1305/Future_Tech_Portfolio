# SecureBuild — Software supply-chain review
A development-time security and dependency review service with a web console, offline scanning CLI, a CycloneDX inventory and optional public advisory queries.

## Architecture
```text
Bounded source input -> secret pattern checks + Dockerfile hygiene + dependency parser
     -> redacted findings + observed package inventory (CycloneDX SBOM)
     -> optional OSV batch query using public package coordinates only
     -> machine-readable report + CI exit status
```
Scans known credential-shaped strings and selected Docker misconfigurations; it never echoes matched secrets. It extracts pinned Python requirements and resolved npm lockfile packages. Its inventory is limited to parsed inputs and is not a complete production dependency graph. It cannot prove code is secure. No exploit generation or intrusive testing.

## Run and demo
```bash
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -v
```
Open http://127.0.0.1:8000. Run the built-in synthetic sample. Observe the redacted findings, dependency inventory and failed quality gate. Change the sample Dockerfile and pinned dependencies; remove the demo credential; run again. Offline PASS_LOCAL_ONLY means no blocking pattern findings in the scanned files, **not** a clean advisory scan.

CLI:
```bash
python cli.py path/to/project --sbom sbom.json --report security-report.json
python cli.py path/to/project --osv --sbom sbom.json
```
Exit 0: no blocking findings under selected mode; 1: blocking finding/advisory; 2: incomplete scan due to size limits or advisory failure. It does not follow symlinks. Only supported text-file types are checked, not binaries or every file extension.

OSV sends package names/versions/ecosystems to https://api.osv.dev, never file contents. Online API call was not verified in this environment. Advisory results identify advisories, not exploitability or full severity.

## Improve
- Compare findings to a vetted synthetic fixture set and measure false positive / false negative rates.
- Integrate a mature dependency resolver and standard SBOM generation/validation tool; add transitive Python dependencies.
- Add approved exceptions with expiration, report signing, and reproducible CI artifact generation.
- Integrate tools such as Trivy, pip-audit or Gitleaks for broader coverage rather than relying on simple regexes.
- Add authenticated API and rate limits before accepting external source.

Interview: What is a software SBOM? What is the difference between a pinned requirement and a resolved dependency? How should a pipeline respond when its advisory service fails?

Resume draft after running: Created a DevSecOps review tool with redacted secret findings, dependency SBOM generation, Dockerfile policy checks and CI-compatible exit codes.
