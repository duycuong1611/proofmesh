# ProofMesh

> Evidence-gated software analysis for student engineering projects.

ProofMesh maps natural-language requirements to **real code, tests, Docker configuration, static-risk findings, and an explainable release-review gate**. It is designed to help students demonstrate that a project is not merely “working on my machine”, but is traceable, testable, and ready for technical review.

![License](https://img.shields.io/badge/license-MIT-green)
![Backend](https://img.shields.io/badge/backend-FastAPI-009688)
![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![Run](https://img.shields.io/badge/run-Docker%20Compose-2496ED)

## The problem

AI-assisted coding makes it easy to generate features quickly, but a reviewer still needs answers to engineering questions:

- Which requirement is actually implemented?
- Which code and test artifacts support that claim?
- What static risks block a technical review?
- Is the project reproducible and observable enough to test under failure?
- What should the team fix first?

ProofMesh answers these questions with an **evidence graph**, **quality gate**, **prioritized action plan**, and a downloadable **Markdown review report**. A requirement is marked `verified` only when direct implementation and direct test evidence are found.

## What works in v0.2.0

- Deterministic requirement extraction from an SRS excerpt, with no API key or cloud model required.
- Bounded static repository scanning for endpoints, tests, Docker assets, dependency manifests, lock files, languages, environment usage, TODOs, and common risky patterns.
- Requirement-to-evidence mapping with direct/contextual evidence strength and a human-readable reason for each status.
- Evidence-gated statuses: `verified`, `implemented`, `needs_review`, and `missing`.
- Explainable release-review gate with traceability, automated test, static-risk, deployment, and scan-completeness checks.
- Prioritized remediation actions and analysis-to-analysis score/risk deltas.
- Markdown report export that redacts secret-like assignment values.
- Reliability experiment plans derived from the observed repository configuration.
- A polished React dashboard, SQLite persistence, Docker Compose, API tests, and GitHub Actions CI.

## Architecture

```mermaid
flowchart LR
    A[Requirements / SRS] --> B[Requirement Extractor]
    C[Repository Workspace] --> D[Bounded Static Scanner]
    B --> E[Evidence Engine]
    D --> E
    E --> F[Evidence Graph]
    D --> G[Risk Rules]
    E --> H[Release Review Gate]
    G --> H
    H --> I[Action Plan + Markdown Report]
    F --> J[React Dashboard]
    I --> J
```

See [docs/architecture.md](docs/architecture.md), [docs/demo.md](docs/demo.md), and the [sandbox validation record](docs/validation.md).

## Run in one command

### Prerequisites

- Docker Desktop
- Git
- Node.js 20.19+ or 22.12+ for local frontend development

```bash
git clone https://github.com/YOUR_USERNAME/proofmesh.git
cd proofmesh
docker compose up --build
```

Open:

- Dashboard: `http://localhost:5173`
- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

Press **Load demo evidence**. The included sample app intentionally contains missing requirements and static risks, so you can demonstrate an evidence gate, action plan, report export, and reliability plan immediately.

Stop the stack:

```bash
docker compose down
```

## Analyze your own project

The scanner analyzes only paths inside `PROOFMESH_WORKSPACE`. This prevents an API request from reading arbitrary host files.

1. Copy your repository into `./examples/your-project`.
2. Start ProofMesh with Docker Compose.
3. On the dashboard, set the workspace path to `/workspace/examples/your-project`.
4. Paste your functional requirements or SRS excerpt and run the analysis.
5. Review the gate and download the Markdown report for your capstone documentation.

Example API flow:

```bash
curl -X POST http://localhost:8000/api/v1/projects \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "My Capstone",
    "requirements_text": "1. Users can register and log in.\n2. The API must have automated tests.\n3. The app must run in Docker with health checks."
  }'

curl -X POST http://localhost:8000/api/v1/projects/PROJECT_ID/analyze \
  -H 'Content-Type: application/json' \
  -d '{"source_path":"/workspace/examples/your-project"}'

curl -OJ http://localhost:8000/api/v1/analyses/ANALYSIS_ID/report.md
```

## API overview

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Service health and version |
| `POST` | `/api/v1/projects` | Create a project and save requirements |
| `GET` | `/api/v1/projects` | List projects |
| `GET` | `/api/v1/projects/{id}/analyses` | View saved analysis history |
| `POST` | `/api/v1/projects/demo` | Seed and analyze the included demo |
| `POST` | `/api/v1/projects/{id}/analyze` | Analyze a workspace path |
| `GET` | `/api/v1/analyses/{id}` | Retrieve a saved analysis |
| `GET` | `/api/v1/analyses/{id}/report.md` | Download a review report |

## Evidence gate semantics

| Status | Meaning |
|---|---|
| `verified` | Direct implementation and direct test evidence were found. |
| `implemented` | Implementation evidence exists, but no sufficiently specific test evidence was found. |
| `needs_review` | Only partial/contextual evidence exists, or static configuration needs a live staging check. |
| `missing` | No credible evidence was found, or a negative security requirement is currently violated. |

> Static evidence is not a substitute for executing a system. ProofMesh intentionally reports evidence, not false certainty.

## Release-review gate

The gate is **not** an automatic production approval. It is an explainable, review-friendly summary of:

- Requirement traceability coverage.
- Presence of supported test files.
- High and medium static risk findings.
- Docker Compose and service health-check signals.
- Whether the bounded repository scan was complete.

Verdicts:

- `READY`: no failed gate; still requires human review.
- `REVIEW_REQUIRED`: no failed gate, but warning signals exist.
- `BLOCKED`: at least one gate failed.

## Test and quality commands

```bash
# Full local verification
make verify

# Backend tests only
make test

# Build and run with Docker
make up
```

`make verify` compiles the backend, runs API/unit tests, installs frontend dependencies deterministically, and produces a production frontend build.

## Security boundaries

- Repository scanning is static; ProofMesh does **not** execute scanned application code.
- Workspace path validation blocks paths outside `PROOFMESH_WORKSPACE`.
- `MAX_FILES` and `MAX_FILE_BYTES` bound read operations.
- Remote git cloning is disabled by default.
- The downloaded report redacts secret-like assignment values, but you should never commit real credentials to a repository.

## Repository structure

```text
proofmesh/
├── backend/                    # FastAPI API, evidence engine, quality gate, report export
├── frontend/                   # React + TypeScript dashboard
├── examples/
│   └── vulnerable-sample-app/  # Repeatable demo target with intentional findings
├── docs/                       # Architecture and demo documentation
├── .github/workflows/ci.yml    # Backend tests and frontend build
├── docker-compose.yml
└── Makefile
```

## Resume-ready description

> Built ProofMesh, an evidence-gated engineering quality platform that maps requirements to code, tests, Docker assets, static risks, release-review gates, remediation actions, and reliability experiments. Implemented FastAPI, React/TypeScript, SQLite, Docker Compose, secure workspace-bound analysis, report export, automated tests, and GitHub Actions CI.
