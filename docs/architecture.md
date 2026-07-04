# Architecture

## System boundary

ProofMesh performs **bounded static analysis only**. It reads eligible text files from a workspace directory and never imports, runs, or shells into the project being analyzed. This avoids pretending that the API is a secure arbitrary-code execution platform.

```mermaid
flowchart TD
    A[Browser Dashboard] -->|REST| B[FastAPI]
    B --> C[(SQLite)]
    B --> D[Workspace Boundary Validator]
    D --> E[Bounded Static Scanner]
    A1[Requirements Text] --> F[Requirement Extractor]
    E --> G[Evidence Engine]
    F --> G
    G --> H[Evidence Gate + Score]
    E --> I[Risk Rules + Reliability Planner]
    H --> J[Action Plan + Markdown Report]
    I --> J
    H --> C
    J --> C
```

## Backend modules

| Module | Responsibility |
|---|---|
| `app/api/routes.py` | HTTP API, project persistence, path validation, analysis history, and report export. |
| `app/services/requirements.py` | Deterministic requirement extraction with no external model dependency. |
| `app/services/scanner.py` | Bounded repository scan, repository fingerprint, language/dependency signals, and explainable static findings. |
| `app/services/evidence.py` | Requirement–artifact mapping, direct/contextual evidence strength, scoring, graph building, and reliability plans. |
| `app/services/quality.py` | Explainable review gate, prioritized actions, and analysis deltas. |
| `app/services/reporting.py` | Markdown report rendering with secret-like value redaction. |
| `app/models.py` | SQLAlchemy models for projects and immutable saved analyses. |

## Evidence gate

A requirement is not marked `verified` merely because a keyword appears in a repository.

```text
direct implementation artifact + direct test artifact -> verified
implementation artifact only                          -> implemented
contextual / infrastructure-only evidence              -> needs_review
no credible artifact or violated negative control      -> missing
```

This is intentionally conservative. Static evidence does not prove an application will behave correctly at runtime.

## Quality gate

The release-review gate combines five explainable checks:

1. Requirement traceability coverage.
2. Automated-test signal.
3. High/medium static risks.
4. Deployment signal from Docker Compose and health checks.
5. Scan completeness.

A failed gate produces `BLOCKED`; warnings produce `REVIEW_REQUIRED`; otherwise the output is `READY`. All states remain review aids, not production guarantees.

## Security decisions

1. **Workspace boundary:** A caller can scan only a directory inside `PROOFMESH_WORKSPACE`. A path like `/etc` is rejected.
2. **Bounded reads:** `MAX_FILES` and `MAX_FILE_BYTES` prevent accidentally scanning huge generated repositories.
3. **No execution:** The target repository is never run, built, tested, or imported by ProofMesh itself.
4. **Git cloning disabled:** `ENABLE_GIT_CLONE` is reserved for a later trusted-worker design.
5. **Report redaction:** Secret-like assignment values are redacted in reports. This does not make committed secrets safe.

## Future production design

For production, move target execution into a queue-backed isolated worker with explicit user approval:

```mermaid
flowchart LR
  API[API] --> Q[Redis / Queue]
  Q --> W[Ephemeral worker]
  W --> S[Read-only source snapshot]
  W --> O[OpenTelemetry / reports]
  W --> DB[(PostgreSQL)]
```

The worker should run with network egress policy, ephemeral filesystems, CPU/memory quotas, a non-root user, signed image provenance, a command allow-list, and a clearly separated tenant workspace before it runs any test or chaos experiment.
