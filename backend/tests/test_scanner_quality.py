from __future__ import annotations

from pathlib import Path

from app.services.evidence import build_evidence
from app.services.quality import build_action_plan, build_quality_gate
from app.services.requirements import extract_requirements
from app.services.scanner import scan_repository


def test_scanner_reports_compose_gap_and_quality_gate(tmp_path: Path) -> None:
    repo = tmp_path / "project"
    repo.mkdir()
    (repo / "app.py").write_text(
        "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/health')\ndef health(): return {'status': 'ok'}\n",
        encoding="utf-8",
    )
    (repo / "test_app.py").write_text("def test_health(): assert True\n", encoding="utf-8")
    (repo / "docker-compose.yml").write_text("services:\n  api:\n    image: example\n", encoding="utf-8")
    (repo / "requirements.txt").write_text("fastapi\n", encoding="utf-8")

    scan = scan_repository(repo, max_files=50, max_file_bytes=100_000)
    rule_ids = {finding.rule_id for finding in scan.findings}
    assert "PM-OPS-001" in rule_ids
    assert "PM-SUPPLY-001" in rule_ids
    assert scan.source_fingerprint
    assert scan.languages["Python"] == 2

    requirements = extract_requirements("1. The service must expose a health endpoint.")
    evidence, _ = build_evidence(requirements, scan)
    quality = build_quality_gate(evidence, scan)
    actions = build_action_plan(evidence, scan, quality)
    assert quality["verdict"] == "review_required"
    assert any(action["kind"] == "risk" for action in actions)
