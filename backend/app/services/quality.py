from __future__ import annotations

from collections import Counter
from typing import Any

from app.services.scanner import ScanResult


SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def _gate(gate_id: str, title: str, status: str, observed: str, recommendation: str) -> dict[str, str]:
    return {
        "id": gate_id,
        "title": title,
        "status": status,
        "observed": observed,
        "recommendation": recommendation,
    }


def build_quality_gate(requirements: list[dict[str, Any]], scan: ScanResult) -> dict[str, Any]:
    """Create an explainable release-review aid, not a claim of production approval."""
    total = len(requirements)
    verified = sum(row["status"] == "verified" for row in requirements)
    coverage = round((verified / total) * 100) if total else 0
    severities = Counter(finding.severity for finding in scan.findings)
    has_healthcheck = any(
        "healthcheck:" in source.content.lower() for source in scan.files if source.path in scan.compose_files
    )

    traceability_status = "pass" if coverage >= 60 else "warn" if coverage > 0 else "fail"
    tests_status = "pass" if scan.tests else "fail"
    risks_status = "fail" if severities["high"] else "warn" if severities["medium"] else "pass"
    if scan.compose_files:
        deployment_status = "pass" if has_healthcheck else "warn"
        deployment_observed = (
            "Compose configuration and at least one healthcheck were detected."
            if has_healthcheck
            else "Compose configuration was detected, but no healthcheck was found."
        )
    else:
        deployment_status = "warn"
        deployment_observed = "No Compose configuration was detected."

    gates = [
        _gate(
            "PM-GATE-TRACE",
            "Requirement traceability",
            traceability_status,
            f"{verified}/{total} requirements have direct code and test evidence ({coverage}%).",
            "Add focused tests and explicit implementation artifacts for unverified requirements.",
        ),
        _gate(
            "PM-GATE-TEST",
            "Automated test signal",
            tests_status,
            f"{len(scan.tests)} supported test file(s) detected.",
            "Add unit or integration tests for critical paths and run them in CI.",
        ),
        _gate(
            "PM-GATE-RISK",
            "Static risk posture",
            risks_status,
            f"{severities['high']} high, {severities['medium']} medium, and {severities['low']} low finding(s).",
            "Resolve high findings before release; triage medium findings with an owner and due date.",
        ),
        _gate(
            "PM-GATE-DEPLOY",
            "Deployment readiness",
            deployment_status,
            deployment_observed,
            "Use reproducible container configuration and define readiness checks for service dependencies.",
        ),
        _gate(
            "PM-GATE-SCAN",
            "Scan completeness",
            "warn" if scan.truncated else "pass",
            "The scan was truncated by configured limits." if scan.truncated else "All eligible files within configured limits were scanned.",
            "Review scan limits before relying on a partial repository result.",
        ),
    ]
    statuses = {gate["status"] for gate in gates}
    verdict = "blocked" if "fail" in statuses else "review_required" if "warn" in statuses else "ready"
    blockers = [gate["title"] for gate in gates if gate["status"] == "fail"]
    return {
        "verdict": verdict,
        "coverage_percent": coverage,
        "blockers": blockers,
        "gates": gates,
        "disclaimer": "This gate summarizes static evidence and does not replace human review, live tests, or a security assessment.",
    }


def build_action_plan(
    requirements: list[dict[str, Any]],
    scan: ScanResult,
    quality_gate: dict[str, Any],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    for finding in sorted(scan.findings, key=lambda item: (SEVERITY_ORDER.get(item.severity, 9), item.rule_id)):
        if finding.severity not in {"high", "medium"}:
            continue
        location = f"{finding.path}:{finding.line}" if finding.path and finding.line else finding.path or "repository"
        actions.append(
            {
                "priority": finding.severity,
                "kind": "risk",
                "title": finding.title,
                "description": finding.remediation or finding.description,
                "reference": location,
            }
        )

    for requirement in requirements:
        if requirement["status"] == "missing":
            actions.append(
                {
                    "priority": "high",
                    "kind": "requirement",
                    "title": f"Implement {requirement['code']}",
                    "description": "Add an explicit code path and a focused automated test that proves this requirement.",
                    "reference": requirement["statement"],
                }
            )
        elif requirement["status"] == "implemented":
            actions.append(
                {
                    "priority": "medium",
                    "kind": "test_gap",
                    "title": f"Test {requirement['code']}",
                    "description": "Implementation evidence exists, but the evidence gate could not find a sufficiently specific test.",
                    "reference": requirement["statement"],
                }
            )

    if quality_gate["verdict"] == "ready" and not actions:
        actions.append(
            {
                "priority": "low",
                "kind": "review",
                "title": "Preserve the evidence baseline",
                "description": "Export the report, run the project in CI, and review changes whenever requirements or dependencies change.",
                "reference": "quality gate",
            }
        )

    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for action in actions:
        key = f"{action['kind']}:{action['title']}"
        if key not in seen:
            seen.add(key)
            deduped.append(action)
    return deduped[:6]


def build_analysis_delta(current_result: dict[str, Any], previous_result: dict[str, Any] | None) -> dict[str, Any]:
    if not previous_result:
        return {
            "available": False,
            "trend": "baseline",
            "summary": "This is the baseline analysis for this project.",
        }

    current_summary = current_result.get("summary", {})
    previous_summary = previous_result.get("summary", {})
    score_change = int(current_summary.get("evidence_score", 0)) - int(previous_summary.get("evidence_score", 0))
    verified_change = int(current_summary.get("requirements_verified", 0)) - int(previous_summary.get("requirements_verified", 0))
    current_risks = len(current_result.get("risk_findings", []))
    previous_risks = len(previous_result.get("risk_findings", []))
    risk_change = current_risks - previous_risks

    if score_change > 0 or risk_change < 0 or verified_change > 0:
        trend = "improved"
    elif score_change < 0 or risk_change > 0 or verified_change < 0:
        trend = "degraded"
    else:
        trend = "unchanged"

    return {
        "available": True,
        "trend": trend,
        "evidence_score_change": score_change,
        "verified_requirements_change": verified_change,
        "risk_findings_change": risk_change,
        "summary": (
            f"Evidence score {score_change:+d}; verified requirements {verified_change:+d}; risk findings {risk_change:+d}."
        ),
    }
