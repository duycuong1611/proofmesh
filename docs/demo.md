# 3-minute demo script

## 0:00–0:25 — Problem

> “AI lets students create projects quickly, but a reviewer still needs to know which requirements are implemented, tested, and deployable. A running screenshot is not enough evidence.”

Open the dashboard at `http://localhost:5173`.

## 0:25–0:50 — Live demo target

Click **Load demo evidence**.

Explain that the included API intentionally has a health endpoint and one test, but also has debug mode, wildcard CORS, a secret-like literal, a TODO, unimplemented authentication/role/audit requirements, and Compose without health checks.

## 0:50–1:25 — Evidence graph

Open **Evidence graph**.

> “ProofMesh extracts each requirement and links it to code, test, or infrastructure artifacts. It labels evidence as direct or contextual. A requirement only becomes verified when direct implementation and direct test evidence are both present.”

Point out the health requirement, then show the missing authentication and audit requirements.

## 1:25–1:55 — Release review gate

Open **Overview**.

> “The gate is explainable. It does not just give a magic score: it shows traceability coverage, test signals, static risks, deployment readiness, and whether the scan was complete.”

Show why the demo is `BLOCKED` and explain that it is a review aid, not an automated production approval.

## 1:55–2:25 — Next best actions + report

> “Instead of listing dozens of warnings, ProofMesh ranks the next actions: remove the secret-like literal, disable debug mode, restrict CORS, implement missing requirements, and add focused tests.”

Click **Download report**. Explain that the Markdown export can be attached to a capstone submission or pull-request review; secret-like assignment values are redacted in the report.

## 2:25–2:50 — Reliability lab

Open **Reliability lab**.

> “The platform turns detected infrastructure into staging-only fault experiments. In this release, it proposes the plan but intentionally does not execute anything against the target app.”

## 2:50–3:00 — Engineering decisions

Mention FastAPI, React/TypeScript, SQLite persistence, API tests, GitHub Actions, Docker Compose, bounded workspace scanning, direct/contextual evidence strength, release gates, diff history, and the future worker-isolation design.

## Before presenting

```bash
make up
```

Use a clean browser tab. The demo action creates a fresh analysis each time, so the dashboard is deterministic after restart.
