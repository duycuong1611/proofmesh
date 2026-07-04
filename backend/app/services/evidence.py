from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from app.services.requirements import Requirement
from app.services.scanner import ScanResult, SourceFile


DOMAIN_ALIASES: dict[str, set[str]] = {
    "registration": {"register", "signup", "sign_up", "create_user", "account"},
    "authentication": {"login", "signin", "sign_in", "authenticate", "auth", "jwt", "token", "password"},
    "authorization": {"role", "permission", "admin", "access", "authorize", "rbac"},
    "audit": {"audit", "audit_log", "activity", "event", "log"},
    "health": {"health", "readiness", "liveness", "status"},
    "container": {"docker", "compose", "container", "healthcheck"},
    "testing": {"test", "tests", "pytest", "unittest", "spec", "coverage", "assert"},
    "secrets": {"secret", "credential", "api_key", "password", "token", "env"},
    "database": {"database", "postgres", "mysql", "sqlite", "mongo"},
}
CATEGORY_TRIGGERS: dict[str, set[str]] = {
    "registration": {"register", "signup", "sign up", "account", "đăng ký"},
    "authentication": {"login", "sign in", "authenticate", "authentication", "password", "đăng nhập", "xác thực"},
    "authorization": {"role", "permission", "access control", "admin", "authorization", "phân quyền", "quyền"},
    "audit": {"audit", "audit log", "record", "event log", "nhật ký", "ghi lại"},
    "health": {"health", "readiness", "liveness", "health endpoint", "sức khoẻ"},
    "container": {"docker", "compose", "container", "health check", "healthcheck", "triển khai"},
    "testing": {"test", "tests", "automated test", "coverage", "kiểm thử", "test tự động"},
    "secrets": {"secret", "credential", "hard-coded", "hardcoded", "api key", "leak", "bí mật", "mật khẩu"},
    "database": {"database", "postgres", "mysql", "sqlite", "mongo", "cơ sở dữ liệu"},
}
NOISY_MATCH_TERMS = {
    "api", "app", "application", "project", "service", "system", "user", "users", "must", "should",
    "have", "with", "every", "each", "all", "not", "run", "using", "used", "action", "recorded",
    "checks", "check", "based", "control", "access", "the", "and", "for", "from", "into", "that",
}


def _tokens(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z][a-z0-9_-]{2,}", text.lower()))
    for token in tuple(tokens):
        tokens.update(part for part in re.split(r"[_-]", token) if len(part) >= 3)
    return tokens


def _categories(requirement: Requirement) -> set[str]:
    statement = requirement.statement.lower()
    keyword_text = " ".join(requirement.keywords)
    haystack = f"{statement} {keyword_text}"
    return {
        category
        for category, triggers in CATEGORY_TRIGGERS.items()
        if any(trigger in haystack for trigger in triggers)
    }


def _find_match(
    source: SourceFile,
    *,
    direct_terms: set[str],
    expanded_terms: set[str],
) -> tuple[int, str, set[str], str] | None:
    file_tokens = _tokens(source.path)
    for number, raw_line in enumerate(source.content.splitlines(), start=1):
        line_tokens = file_tokens | _tokens(raw_line)
        direct = line_tokens & direct_terms
        contextual = line_tokens & expanded_terms
        if direct:
            return number, raw_line.strip()[:260], direct, "direct"
        if contextual:
            return number, raw_line.strip()[:260], contextual, "contextual"
    return None


def _evidence_item(
    kind: str,
    source: SourceFile,
    line: int,
    excerpt: str,
    matched_terms: set[str],
    strength: str,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "path": source.path,
        "line": line,
        "excerpt": excerpt,
        "matched_terms": sorted(matched_terms)[:8],
        "strength": strength,
        "reason": (
            "Direct requirement term matched" if strength == "direct" else "Domain-specific contextual term matched"
        ),
    }


def _expand_terms(requirement: Requirement) -> tuple[set[str], set[str], set[str]]:
    direct = {term for term in requirement.keywords if term not in NOISY_MATCH_TERMS and len(term) >= 3}
    categories = _categories(requirement)
    expanded = set(direct)
    for category in categories:
        expanded.update(DOMAIN_ALIASES[category])
    return direct, {term for term in expanded if len(term) >= 3}, categories


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, int]] = set()
    output: list[dict[str, Any]] = []
    for item in items:
        key = (item["kind"], item["path"], item["line"])
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output[:8]


def _compose_has_healthcheck(scan: ScanResult) -> bool:
    return any(
        "healthcheck:" in source.content.lower()
        for source in scan.files
        if source.path in scan.compose_files
    )


def _infrastructure_evidence(requirement: Requirement, scan: ScanResult, categories: set[str]) -> list[dict[str, Any]]:
    require_healthcheck = "health check" in requirement.statement.lower() or "healthcheck" in requirement.statement.lower()
    evidence: list[dict[str, Any]] = []
    for source in scan.files:
        if source.path in scan.compose_files and "container" in categories:
            health_line = next(
                (index for index, raw in enumerate(source.content.splitlines(), start=1) if "healthcheck:" in raw.lower()),
                1,
            )
            matched = {"healthcheck"} if health_line > 1 else {"compose"}
            strength = "direct" if (not require_healthcheck or health_line > 1) else "contextual"
            evidence.append(_evidence_item("infrastructure", source, health_line, source.path, matched, strength))
        if source.path in scan.dockerfiles and "container" in categories:
            evidence.append(_evidence_item("infrastructure", source, 1, source.path, {"docker"}, "direct"))
    return _dedupe(evidence)


def _status_reason(
    *,
    status: str,
    has_code: bool,
    has_test: bool,
    infra_requirement: bool,
    security_requirement: bool,
) -> str:
    if security_requirement:
        return (
            "A secret-like literal was found, so this negative security requirement is not satisfied."
            if status == "missing"
            else "No secret-like literal was detected, but static scanning cannot prove secrets are absent."
        )
    if infra_requirement:
        return "Static container configuration was found; verify startup and readiness in a staging environment."
    if status == "verified":
        return "Direct implementation and direct test evidence were found."
    if status == "implemented":
        return "Implementation evidence was found, but no sufficiently specific test evidence was found."
    if has_code or has_test:
        return "Only weak or partial static evidence was found; a reviewer should validate the behavior."
    return "No credible static evidence matched this requirement."


def build_evidence(requirements: list[Requirement], scan: ScanResult) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    requirement_rows: list[dict[str, Any]] = []
    graph_nodes: list[dict[str, Any]] = []
    graph_edges: list[dict[str, Any]] = []
    has_secret_finding = any(finding.rule_id == "PM-SEC-001" for finding in scan.findings)

    for requirement in requirements:
        direct_terms, match_terms, categories = _expand_terms(requirement)
        implementation: list[dict[str, Any]] = []
        tests: list[dict[str, Any]] = []
        infrastructure: list[dict[str, Any]] = []
        strong_implementation = False
        strong_test = False
        infra_requirement = "container" in categories
        security_requirement = "secrets" in categories and any(
            phrase in requirement.statement.lower()
            for phrase in ("must not", "not leak", "no secret", "no credential", "hard-coded", "hardcoded", "không")
        )

        if infra_requirement:
            infrastructure = _infrastructure_evidence(requirement, scan, categories)
        elif not security_requirement:
            for source in scan.files:
                matched = _find_match(source, direct_terms=direct_terms, expanded_terms=match_terms)
                if not matched:
                    continue
                line, excerpt, matched_terms, strength = matched
                item = _evidence_item(
                    "test" if source.is_test else "code",
                    source,
                    line,
                    excerpt,
                    matched_terms,
                    strength,
                )
                if source.is_test:
                    tests.append(item)
                    strong_test = strong_test or strength == "direct"
                elif source.path not in scan.compose_files and source.path not in scan.dockerfiles:
                    implementation.append(item)
                    strong_implementation = strong_implementation or strength == "direct"

        implementation, tests, infrastructure = map(_dedupe, (implementation, tests, infrastructure))
        has_code = bool(implementation)
        has_test = bool(tests)

        if security_requirement:
            status = "missing" if has_secret_finding else "needs_review"
        elif infra_requirement:
            if not infrastructure:
                status = "missing"
            elif "health check" in requirement.statement.lower() and not _compose_has_healthcheck(scan):
                status = "implemented"
            else:
                status = "needs_review"
        elif has_code and has_test and strong_implementation and strong_test:
            status = "verified"
        elif has_code:
            status = "implemented" if strong_implementation else "needs_review"
        elif has_test:
            status = "needs_review"
        else:
            status = "missing"

        evidence = implementation + tests + infrastructure
        confidence = "high" if status == "verified" else "medium" if status == "implemented" else "low"
        requirement_rows.append(
            {
                "code": requirement.code,
                "statement": requirement.statement,
                "keywords": requirement.keywords,
                "categories": sorted(categories),
                "status": status,
                "confidence": confidence,
                "status_reason": _status_reason(
                    status=status,
                    has_code=has_code,
                    has_test=has_test,
                    infra_requirement=infra_requirement,
                    security_requirement=security_requirement,
                ),
                "evidence": evidence,
                "implementation_count": len(implementation),
                "test_count": len(tests),
                "infrastructure_count": len(infrastructure),
            }
        )
        graph_nodes.append({"id": requirement.code, "label": requirement.code, "type": "requirement", "status": status})
        for item in evidence:
            evidence_id = f"{item['kind']}:{item['path']}:{item['line']}"
            graph_nodes.append(
                {
                    "id": evidence_id,
                    "label": f"{item['path']}:{item['line']}",
                    "type": item["kind"],
                    "status": "evidence",
                }
            )
            graph_edges.append({"from": requirement.code, "to": evidence_id, "kind": item["kind"]})

    status_counts = Counter(row["status"] for row in requirement_rows)
    return requirement_rows, {
        "nodes": list({node["id"]: node for node in graph_nodes}.values()),
        "edges": graph_edges,
        "status_counts": dict(status_counts),
    }


def build_reliability_plan(scan: ScanResult) -> list[dict[str, str]]:
    services_hint = ", ".join(scan.compose_services) or ", ".join(Path(path).name for path in scan.compose_files) or "application service"
    plan = [
        {
            "id": "REL-01",
            "experiment": "Dependency readiness delay",
            "blast_radius": "API startup and first request path",
            "procedure": "In a staging-only environment, delay a database or cache dependency while starting the API. Observe retries, health checks, and user-visible errors.",
            "success_signal": "The API reports unhealthy or retries safely instead of serving false-success responses.",
        },
        {
            "id": "REL-02",
            "experiment": "Latency injection",
            "blast_radius": "Critical request path",
            "procedure": "Add 2–5 seconds of latency to one downstream call in a staging-only environment.",
            "success_signal": "Timeouts are bounded, errors are observable, and the UI gives a recoverable message.",
        },
        {
            "id": "REL-03",
            "experiment": "Service restart",
            "blast_radius": services_hint,
            "procedure": "Restart one non-edge service during normal staging traffic and verify recovery behavior.",
            "success_signal": "Health checks detect the interruption and the system returns to a known-good state.",
        },
    ]
    if scan.compose_files and not _compose_has_healthcheck(scan):
        plan.append(
            {
                "id": "REL-04",
                "experiment": "Health-check contract",
                "blast_radius": "Compose startup ordering and service readiness",
                "procedure": "Add HTTP or command health checks, then intentionally fail the dependency and confirm dependent services do not claim readiness early.",
                "success_signal": "Compose exposes an unhealthy state and dependent services wait or fail predictably.",
            }
        )
    if not scan.compose_files:
        plan.append(
            {
                "id": "REL-04",
                "experiment": "Containerization gap",
                "blast_radius": "Reproducibility and deployment",
                "procedure": "Add a minimal Dockerfile and Compose file before running fault experiments.",
                "success_signal": "The environment starts reproducibly from a clean machine.",
            }
        )
    return plan


def calculate_score(requirements: list[dict[str, Any]], scan: ScanResult) -> dict[str, int]:
    if not requirements:
        requirements_score = 0
    else:
        weights = {"verified": 100, "implemented": 65, "needs_review": 40, "missing": 0}
        requirements_score = round(sum(weights[row["status"]] for row in requirements) / len(requirements))

    severity_penalty = {"high": 18, "medium": 8, "low": 3}
    risk_penalty = sum(severity_penalty.get(finding.severity, 0) for finding in scan.findings)
    reliability_score = max(0, 100 - risk_penalty)
    evidence_score = round(requirements_score * 0.7 + reliability_score * 0.3)
    return {
        "evidence_score": evidence_score,
        "requirements_score": requirements_score,
        "reliability_readiness": reliability_score,
    }
