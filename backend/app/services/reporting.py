from __future__ import annotations

import re
from typing import Any

from app.models import Analysis, Project


_SECRET_VALUE = re.compile(r"(?i)((?:api[_-]?key|secret|password|token)\s*[:=]\s*[\"'])[^\"'\n]+([\"'])")


def _redact(text: str | None) -> str:
    if not text:
        return ""
    return _SECRET_VALUE.sub(r"\1<redacted>\2", text)


def _bullet(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- None"


def build_markdown_report(project: Project, analysis: Analysis) -> str:
    result: dict[str, Any] = analysis.result
    summary = result.get("summary", {})
    quality_gate = result.get("quality_gate", {})
    metadata = result.get("metadata", {})
    lines = [
        f"# ProofMesh Review Report — {project.name}",
        "",
        f"- Analysis ID: `{analysis.id}`",
        f"- Generated: `{analysis.created_at.isoformat()}`",
        f"- Source fingerprint: `{metadata.get('source_fingerprint', 'unknown')}`",
        f"- Scan root: `{analysis.source_path}`",
        "",
        "## Evidence Summary",
        "",
        f"- Evidence score: **{summary.get('evidence_score', 0)}/100**",
        f"- Verified requirements: **{summary.get('requirements_verified', 0)}/{summary.get('requirements_total', 0)}**",
        f"- Files scanned: **{summary.get('files_scanned', 0)}**",
        f"- Static risk findings: **{len(result.get('risk_findings', []))}**",
        "",
        "## Release Review Gate",
        "",
        f"**Verdict: {str(quality_gate.get('verdict', 'review_required')).upper()}**",
        "",
    ]
    for gate in quality_gate.get("gates", []):
        lines.extend(
            [
                f"- **{gate.get('title', 'Gate')}** — `{str(gate.get('status', 'warn')).upper()}`",
                f"  - Observed: {gate.get('observed', '')}",
                f"  - Next step: {gate.get('recommendation', '')}",
            ]
        )

    lines.extend(["", "## Requirement Traceability", ""])
    for requirement in result.get("requirements", []):
        lines.extend(
            [
                f"### {requirement.get('code', 'R-?')} — {str(requirement.get('status', 'missing')).upper()}",
                requirement.get("statement", ""),
                "",
                f"- Confidence: {requirement.get('confidence', 'low')}",
                f"- Reason: {requirement.get('status_reason', '')}",
            ]
        )
        evidence = requirement.get("evidence", [])
        if evidence:
            lines.append("- Evidence:")
            for item in evidence[:5]:
                lines.append(
                    f"  - `{item.get('kind', 'artifact')}` `{item.get('path', '')}:{item.get('line', 0)}` ({item.get('strength', 'contextual')})"
                )
        else:
            lines.append("- Evidence: none detected")
        lines.append("")

    lines.extend(["## Prioritized Actions", ""])
    for action in result.get("action_plan", []):
        lines.extend(
            [
                f"- **[{str(action.get('priority', 'low')).upper()}] {action.get('title', '')}**",
                f"  - {action.get('description', '')}",
                f"  - Reference: {action.get('reference', '')}",
            ]
        )
    if not result.get("action_plan"):
        lines.append("- No action plan was generated.")

    lines.extend(["", "## Static Risk Findings", ""])
    findings = result.get("risk_findings", [])
    if findings:
        for finding in findings:
            location = finding.get("path") or "repository"
            if finding.get("line"):
                location = f"{location}:{finding['line']}"
            lines.extend(
                [
                    f"- **[{str(finding.get('severity', 'low')).upper()}] {finding.get('title', '')}** (`{finding.get('rule_id', '')}`)",
                    f"  - Location: `{location}`",
                    f"  - Finding: {_redact(finding.get('description'))}",
                    f"  - Remediation: {_redact(finding.get('remediation'))}",
                ]
            )
            safe_excerpt = _redact(finding.get("excerpt")).replace("`", "'")
            if safe_excerpt:
                lines.append(f"  - Evidence snippet: `{safe_excerpt}`")
    else:
        lines.append("- No static patterns matched.")

    lines.extend(
        [
            "",
            "## Reliability Experiments",
            "",
            _bullet(
                [
                    f"**{item.get('id', '')} — {item.get('experiment', '')}:** {item.get('success_signal', '')}"
                    for item in result.get("reliability_plan", [])
                ]
            ),
            "",
            "> This report summarizes bounded static evidence. It is not proof of runtime correctness, production readiness, or absence of security issues.",
            "",
        ]
    )
    return "\n".join(lines)
