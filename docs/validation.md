# Sandbox Validation Record

This repository was validated in a clean sandbox before packaging.

| Check | Result |
|---|---|
| Python syntax | `python -m compileall -q app` passed |
| Backend test suite | `6 passed` |
| API smoke test | Health, demo analysis, release gate, report export, analysis history, and report redaction passed |
| Python package build | `proofmesh_api-0.2.0-py3-none-any.whl` created |
| Frontend production build | TypeScript + Vite build passed |
| Frontend preview | Served the built application successfully on a local preview port |
| Dependency audit | `npm audit` reported `0 vulnerabilities` after the Vite update |
| Docker Compose runtime | Not run in this sandbox because a Docker engine was unavailable |

## Re-run locally

```bash
make verify
make up
```

After Docker starts, open `http://localhost:5173`, click **Load demo evidence**, and download the generated report from the dashboard.
