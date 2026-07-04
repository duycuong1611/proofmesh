from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".rs", ".rb", ".php", ".cs",
    ".sql", ".html", ".css", ".scss", ".md", ".yml", ".yaml", ".json", ".toml", ".env",
    ".sh", ".dockerfile", ".txt", ".lock",
}
SPECIAL_FILENAMES = {
    "dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "pipfile.lock", "cargo.lock",
    "go.sum", "uv.lock", "gemfile.lock",
}
IGNORE_PARTS = {
    ".git", "node_modules", ".venv", "venv", "dist", "build", "coverage", "__pycache__", ".next",
}
DEPENDENCY_MANIFESTS = {
    "package.json", "package-lock.json", "pyproject.toml", "requirements.txt", "pipfile", "poetry.lock",
    "go.mod", "go.sum", "cargo.toml", "cargo.lock", "gemfile", "gemfile.lock", "pom.xml", "build.gradle",
}
LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "pipfile.lock", "cargo.lock", "go.sum", "uv.lock", "gemfile.lock"}
LANGUAGE_BY_SUFFIX = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
    ".java": "Java", ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".cs": "C#",
    ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".md": "Markdown",
    ".yml": "YAML", ".yaml": "YAML", ".json": "JSON", ".toml": "TOML", ".sh": "Shell",
}
SECRET_PATTERN = re.compile(
    r"(?i)(?:api[_-]?key|secret|password|token)\s*[:=]\s*[\"'][^\"'\n]{8,}[\"']"
)
DEBUG_PATTERN = re.compile(r"(?i)debug\s*=\s*true|app\.run\([^\n]*debug\s*=\s*true")
WILDCARD_CORS_PATTERN = re.compile(r"(?i)(?:allow_origins|origins)\s*=\s*\[?\s*[\"']\*[\"']")
INSECURE_TLS_PATTERN = re.compile(r"(?i)verify\s*=\s*false|rejectunauthorized\s*:\s*false|sslmode\s*=\s*(?:disable|allow)")
SHELL_TRUE_PATTERN = re.compile(r"(?i)(?:subprocess\.(?:run|call|popen)|exec)\([^\n]{0,240}shell\s*=\s*true")
TODO_PATTERN = re.compile(r"(?i)\b(?:TODO|FIXME|HACK)\b")
ENDPOINT_PATTERN = re.compile(
    r"(?:@(?:app|router)\.(?:get|post|put|patch|delete)|(?:app|router)\.(?:get|post|put|patch|delete))\s*\(\s*[\"']([^\"']+)"
)
ENV_PATTERN = re.compile(r"(?:os\.getenv|os\.environ|getenv|process\.env)\s*\(?\s*[\"']([A-Z][A-Z0-9_]+)")


@dataclass(frozen=True)
class SourceFile:
    path: str
    absolute_path: Path
    content: str
    line_count: int
    digest: str
    is_test: bool
    language: str


@dataclass(frozen=True)
class ScannerFinding:
    rule_id: str
    severity: str
    title: str
    description: str
    path: str | None = None
    line: int | None = None
    excerpt: str | None = None
    remediation: str | None = None


@dataclass
class ScanResult:
    root: str
    files: list[SourceFile] = field(default_factory=list)
    endpoints: list[dict] = field(default_factory=list)
    environment_variables: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    compose_files: list[str] = field(default_factory=list)
    dockerfiles: list[str] = field(default_factory=list)
    dependency_files: list[str] = field(default_factory=list)
    lock_files: list[str] = field(default_factory=list)
    compose_services: list[str] = field(default_factory=list)
    languages: dict[str, int] = field(default_factory=dict)
    source_fingerprint: str = ""
    findings: list[ScannerFinding] = field(default_factory=list)
    truncated: bool = False


def _line_number(text: str, start: int) -> int:
    return text.count("\n", 0, start) + 1


def _excerpt(text: str, line_number: int, radius: int = 0) -> str:
    lines = text.splitlines()
    start = max(0, line_number - 1 - radius)
    end = min(len(lines), line_number + radius)
    return "\n".join(lines[start:end]).strip()[:300]


def _is_text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTENSIONS or path.name.lower() in SPECIAL_FILENAMES


def _is_test_path(path: Path) -> bool:
    name = path.name.lower()
    return (
        name.startswith("test_")
        or name.endswith(("_test.py", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx", ".spec.js"))
        or "tests" in {part.lower() for part in path.parts}
    )


def _language_for(path: Path) -> str:
    if path.name.lower() == "dockerfile":
        return "Dockerfile"
    if path.name.lower().startswith("docker-compose") or path.name.lower().startswith("compose"):
        return "YAML"
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower(), "Text")


def _iter_candidate_files(root: Path) -> Iterable[Path]:
    for item in root.rglob("*"):
        if not item.is_file():
            continue
        if any(part in IGNORE_PARTS for part in item.relative_to(root).parts):
            continue
        if _is_text_file(item):
            yield item


def _compose_service_names(content: str) -> list[str]:
    """Best-effort Compose service extraction without executing or parsing untrusted YAML tags."""
    services: list[str] = []
    inside_services = False
    for line in content.splitlines():
        if re.match(r"^services\s*:\s*(?:#.*)?$", line):
            inside_services = True
            continue
        if not inside_services:
            continue
        if line and not line[0].isspace():
            break
        matched = re.match(r"^\s{2}([A-Za-z0-9_-]+)\s*:\s*(?:#.*)?$", line)
        if matched:
            services.append(matched.group(1))
    return services


def _append_pattern_findings(
    result: ScanResult,
    *,
    content: str,
    relative: str,
    pattern: re.Pattern[str],
    rule_id: str,
    severity: str,
    title: str,
    description: str,
    remediation: str,
) -> None:
    for match in pattern.finditer(content):
        line = _line_number(content, match.start())
        result.findings.append(
            ScannerFinding(
                rule_id=rule_id,
                severity=severity,
                title=title,
                description=description,
                path=relative,
                line=line,
                excerpt=_excerpt(content, line),
                remediation=remediation,
            )
        )


def _add_repository_level_findings(result: ScanResult) -> None:
    if not result.tests:
        result.findings.append(
            ScannerFinding(
                rule_id="PM-TEST-001",
                severity="high",
                title="No automated tests detected",
                description="No supported test file was found in the scanned repository.",
                remediation="Add focused unit or integration tests for critical requirements and run them in CI.",
            )
        )

    compose_sources = [source for source in result.files if source.path in result.compose_files]
    if compose_sources and not any("healthcheck:" in source.content.lower() for source in compose_sources):
        result.findings.append(
            ScannerFinding(
                rule_id="PM-OPS-001",
                severity="medium",
                title="Compose file has no health checks",
                description="Docker Compose was detected, but no service healthcheck was found.",
                path=result.compose_files[0],
                remediation="Define health checks for stateful or API services and make dependent services wait for readiness.",
            )
        )

    has_manifest = any(Path(path).name.lower() in DEPENDENCY_MANIFESTS for path in result.dependency_files)
    if has_manifest and not result.lock_files:
        result.findings.append(
            ScannerFinding(
                rule_id="PM-SUPPLY-001",
                severity="low",
                title="Dependency versions are not locked",
                description="A dependency manifest was detected without a recognized lock file.",
                remediation="Add and commit an appropriate lock file or use pinned, reproducible dependency versions.",
            )
        )


def scan_repository(root: Path, *, max_files: int, max_file_bytes: int) -> ScanResult:
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Source path does not exist or is not a directory: {root}")

    result = ScanResult(root=str(root))
    candidates = sorted(_iter_candidate_files(root), key=lambda item: str(item).lower())
    if len(candidates) > max_files:
        result.truncated = True
        candidates = candidates[:max_files]
        result.findings.append(
            ScannerFinding(
                rule_id="PM-SCAN-001",
                severity="medium",
                title="Repository scan was truncated",
                description=f"Only the first {max_files} eligible text files were scanned.",
                remediation="Raise MAX_FILES only after reviewing the resource impact.",
            )
        )

    language_counts: Counter[str] = Counter()
    for path in candidates:
        try:
            if path.stat().st_size > max_file_bytes:
                result.findings.append(
                    ScannerFinding(
                        rule_id="PM-SCAN-002",
                        severity="low",
                        title="Large source file skipped",
                        description=f"{path.name} exceeds the configured file-size limit.",
                        path=str(path.relative_to(root)),
                        remediation="Split generated assets from hand-written source or raise MAX_FILE_BYTES carefully.",
                    )
                )
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        relative = str(path.relative_to(root)).replace("\\", "/")
        language = _language_for(path)
        source_file = SourceFile(
            path=relative,
            absolute_path=path,
            content=content,
            line_count=max(1, len(content.splitlines())),
            digest=hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest()[:12],
            is_test=_is_test_path(path),
            language=language,
        )
        result.files.append(source_file)
        language_counts[language] += 1
        lower_name = path.name.lower()
        if source_file.is_test:
            result.tests.append(relative)
        if lower_name in {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}:
            result.compose_files.append(relative)
            result.compose_services.extend(_compose_service_names(content))
        if lower_name == "dockerfile":
            result.dockerfiles.append(relative)
        if lower_name in DEPENDENCY_MANIFESTS:
            result.dependency_files.append(relative)
        if lower_name in LOCK_FILES:
            result.lock_files.append(relative)

        for endpoint_match in ENDPOINT_PATTERN.finditer(content):
            result.endpoints.append(
                {
                    "path": endpoint_match.group(1),
                    "file": relative,
                    "line": _line_number(content, endpoint_match.start()),
                }
            )
        result.environment_variables.extend(ENV_PATTERN.findall(content))

        _append_pattern_findings(
            result,
            content=content,
            relative=relative,
            pattern=SECRET_PATTERN,
            rule_id="PM-SEC-001",
            severity="high",
            title="Possible hard-coded secret",
            description="A token, password, API key, or secret-like assignment appears in source code.",
            remediation="Move the secret to a secret manager or environment variable, rotate it, and remove it from git history.",
        )
        _append_pattern_findings(
            result,
            content=content,
            relative=relative,
            pattern=DEBUG_PATTERN,
            rule_id="PM-SEC-002",
            severity="medium",
            title="Debug mode enabled",
            description="Debug mode can expose detailed errors or unsafe behavior in deployed environments.",
            remediation="Read debug settings from a secure environment-specific configuration and default to false.",
        )
        _append_pattern_findings(
            result,
            content=content,
            relative=relative,
            pattern=WILDCARD_CORS_PATTERN,
            rule_id="PM-SEC-003",
            severity="medium",
            title="Wildcard CORS policy",
            description="Allowing every origin is unsafe for authenticated browser clients.",
            remediation="Use an explicit allow-list of trusted frontend origins.",
        )
        _append_pattern_findings(
            result,
            content=content,
            relative=relative,
            pattern=INSECURE_TLS_PATTERN,
            rule_id="PM-SEC-004",
            severity="high",
            title="TLS certificate validation may be disabled",
            description="A transport setting appears to allow unverified TLS connections.",
            remediation="Require certificate verification and use a trusted CA bundle in every environment.",
        )
        _append_pattern_findings(
            result,
            content=content,
            relative=relative,
            pattern=SHELL_TRUE_PATTERN,
            rule_id="PM-SEC-005",
            severity="high",
            title="Shell command execution pattern",
            description="A process invocation appears to use shell=True, increasing command-injection risk.",
            remediation="Pass an explicit argument list, validate inputs, and avoid invoking a shell for application data.",
        )
        for match in TODO_PATTERN.finditer(content):
            line = _line_number(content, match.start())
            result.findings.append(
                ScannerFinding(
                    rule_id="PM-MAINT-001",
                    severity="low",
                    title="Unresolved maintenance marker",
                    description="A TODO, FIXME, or HACK marker was found in a scanned source file.",
                    path=relative,
                    line=line,
                    excerpt=_excerpt(content, line),
                    remediation="Convert the marker into a tracked issue or resolve it before release.",
                )
            )

    result.environment_variables = sorted(set(result.environment_variables))
    result.compose_services = sorted(set(result.compose_services))
    result.languages = dict(sorted(language_counts.items(), key=lambda item: (-item[1], item[0])))
    fingerprint_input = "\n".join(f"{source.path}:{source.digest}" for source in sorted(result.files, key=lambda item: item.path))
    result.source_fingerprint = hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest()[:16] if fingerprint_input else "empty"
    _add_repository_level_findings(result)
    return result
