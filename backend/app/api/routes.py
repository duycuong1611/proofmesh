from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.models import Analysis, Project
from app.schemas import AnalyzeRequest, AnalysisRead, ProjectCreate, ProjectRead, ProjectWithAnalysis
from app.services.evidence import build_evidence, build_reliability_plan, calculate_score
from app.services.quality import build_action_plan, build_analysis_delta, build_quality_gate
from app.services.reporting import build_markdown_report
from app.services.requirements import extract_requirements
from app.services.scanner import scan_repository

router = APIRouter(tags=["proofmesh"])
SessionDep = Annotated[Session, Depends(get_session)]

DEMO_REQUIREMENTS = """1. Users can register and authenticate using email and password.
2. The API must enforce role-based access for student and admin users.
3. Every admin action must be recorded in an audit log.
4. The service must expose a health endpoint.
5. The project must have automated tests for authentication and access control.
6. The application must run with Docker Compose and service health checks.
7. The API must not leak hard-coded credentials or secrets.
"""


def _project_read(project: Project) -> ProjectRead:
    latest_analysis_id = project.analyses[0].id if project.analyses else None
    return ProjectRead(
        id=project.id,
        name=project.name,
        requirements_text=project.requirements_text,
        source_path=project.source_path,
        created_at=project.created_at,
        updated_at=project.updated_at,
        latest_analysis_id=latest_analysis_id,
    )


def _analysis_read(analysis: Analysis) -> AnalysisRead:
    return AnalysisRead(
        id=analysis.id,
        project_id=analysis.project_id,
        source_path=analysis.source_path,
        created_at=analysis.created_at,
        result=analysis.result,
    )


def _workspace_path(raw_path: str) -> Path:
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = settings.workspace / candidate
    resolved = candidate.resolve()
    workspace = settings.workspace.resolve()
    try:
        resolved.relative_to(workspace)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Source path is outside the configured PROOFMESH_WORKSPACE. "
                f"Allowed workspace: {workspace}"
            ),
        ) from exc
    if not resolved.exists() or not resolved.is_dir():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Source path does not exist or is not a directory: {resolved}",
        )
    return resolved


def _latest_analysis(project_id: str, session: Session) -> Analysis | None:
    return session.scalars(
        select(Analysis).where(Analysis.project_id == project_id).order_by(Analysis.created_at.desc())
    ).first()


def _run_analysis(project: Project, source_path: Path, session: Session) -> Analysis:
    requirements = extract_requirements(project.requirements_text)
    if not requirements:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Add at least one requirement before running an analysis.",
        )

    previous_analysis = _latest_analysis(project.id, session)
    try:
        scan = scan_repository(
            source_path,
            max_files=settings.max_files,
            max_file_bytes=settings.max_file_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    evidence_rows, graph = build_evidence(requirements, scan)
    risk_findings = [
        {
            "rule_id": finding.rule_id,
            "severity": finding.severity,
            "title": finding.title,
            "description": finding.description,
            "path": finding.path,
            "line": finding.line,
            "excerpt": finding.excerpt,
            "remediation": finding.remediation,
        }
        for finding in scan.findings
    ]
    quality_gate = build_quality_gate(evidence_rows, scan)
    result = {
        "summary": {
            **calculate_score(evidence_rows, scan),
            "requirements_total": len(evidence_rows),
            "requirements_verified": sum(row["status"] == "verified" for row in evidence_rows),
            "requirements_implemented": sum(row["status"] == "implemented" for row in evidence_rows),
            "requirements_missing": sum(row["status"] == "missing" for row in evidence_rows),
            "files_scanned": len(scan.files),
            "endpoints_detected": len(scan.endpoints),
            "test_files_detected": len(scan.tests),
            "scan_truncated": scan.truncated,
        },
        "requirements": evidence_rows,
        "graph": graph,
        "repository": {
            "root": str(source_path),
            "endpoints": scan.endpoints,
            "tests": scan.tests,
            "compose_files": scan.compose_files,
            "dockerfiles": scan.dockerfiles,
            "compose_services": scan.compose_services,
            "environment_variables": scan.environment_variables,
            "dependency_files": scan.dependency_files,
            "lock_files": scan.lock_files,
            "languages": scan.languages,
        },
        "metadata": {
            "scanner_version": "0.2.0",
            "source_fingerprint": scan.source_fingerprint,
            "scan_mode": "static-only",
        },
        "risk_findings": risk_findings,
        "quality_gate": quality_gate,
        "action_plan": build_action_plan(evidence_rows, scan, quality_gate),
        "reliability_plan": build_reliability_plan(scan),
        "disclaimer": (
            "ProofMesh reports bounded static evidence only. Verified means direct implementation and test artifacts "
            "were found; it does not guarantee runtime correctness, security, or production readiness."
        ),
    }
    result["delta"] = build_analysis_delta(result, previous_analysis.result if previous_analysis else None)
    analysis = Analysis(project_id=project.id, source_path=str(source_path), result=result)
    project.source_path = str(source_path)
    session.add(analysis)
    session.add(project)
    session.commit()
    session.refresh(analysis)
    session.refresh(project)
    return analysis


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(session: SessionDep) -> list[ProjectRead]:
    projects = session.scalars(select(Project).order_by(Project.updated_at.desc())).all()
    return [_project_read(project) for project in projects]


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, session: SessionDep) -> ProjectRead:
    project = Project(name=payload.name.strip(), requirements_text=payload.requirements_text.strip())
    session.add(project)
    session.commit()
    session.refresh(project)
    return _project_read(project)


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, session: SessionDep) -> ProjectRead:
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    _ = project.analyses
    return _project_read(project)


@router.get("/projects/{project_id}/analyses", response_model=list[AnalysisRead])
def list_project_analyses(project_id: str, session: SessionDep) -> list[AnalysisRead]:
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    analyses = session.scalars(
        select(Analysis).where(Analysis.project_id == project_id).order_by(Analysis.created_at.desc())
    ).all()
    return [_analysis_read(analysis) for analysis in analyses]


@router.post("/projects/{project_id}/analyze", response_model=AnalysisRead)
def analyze_project(project_id: str, payload: AnalyzeRequest, session: SessionDep) -> AnalysisRead:
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    source_path = _workspace_path(payload.source_path)
    return _analysis_read(_run_analysis(project, source_path, session))


@router.post("/projects/demo", response_model=ProjectWithAnalysis, status_code=status.HTTP_201_CREATED)
def create_demo_project(session: SessionDep) -> ProjectWithAnalysis:
    demo_path = _workspace_path(str(settings.demo_source_path))
    project = Project(name="Vulnerable Demo API", requirements_text=DEMO_REQUIREMENTS)
    session.add(project)
    session.commit()
    session.refresh(project)
    analysis = _run_analysis(project, demo_path, session)
    _ = project.analyses
    return ProjectWithAnalysis(project=_project_read(project), analysis=_analysis_read(analysis))


@router.get("/analyses/{analysis_id}", response_model=AnalysisRead)
def get_analysis(analysis_id: str, session: SessionDep) -> AnalysisRead:
    analysis = session.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    return _analysis_read(analysis)


@router.get("/analyses/{analysis_id}/report.md", response_class=PlainTextResponse)
def export_analysis_report(analysis_id: str, session: SessionDep) -> PlainTextResponse:
    analysis = session.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    project = session.get(Project, analysis.project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    safe_name = re.sub(r"[^a-z0-9]+", "-", project.name.lower()).strip("-") or "project"
    return PlainTextResponse(
        build_markdown_report(project, analysis),
        headers={"Content-Disposition": f'attachment; filename="proofmesh-{safe_name}-report.md"'},
    )
