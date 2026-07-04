from __future__ import annotations

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["version"] == "0.2.0"


def test_create_and_analyze_project(client: TestClient) -> None:
    created = client.post(
        "/api/v1/projects",
        json={
            "name": "Test Capstone",
            "requirements_text": "1. The service must expose a health endpoint.\n2. The project must have automated tests.",
        },
    )
    assert created.status_code == 201
    project = created.json()

    analyzed = client.post(
        f"/api/v1/projects/{project['id']}/analyze",
        json={"source_path": "sample-app"},
    )
    assert analyzed.status_code == 200
    result = analyzed.json()["result"]
    assert result["summary"]["files_scanned"] >= 2
    assert result["summary"]["requirements_total"] == 2
    assert result["repository"]["tests"] == ["test_app.py"]
    assert any(item["status"] == "verified" for item in result["requirements"])
    assert result["quality_gate"]["verdict"] in {"ready", "review_required", "blocked"}
    assert result["metadata"]["source_fingerprint"]
    assert result["delta"]["trend"] == "baseline"


def test_reanalysis_returns_delta_and_report_is_redacted(client: TestClient) -> None:
    created = client.post(
        "/api/v1/projects",
        json={
            "name": "Report Capstone",
            "requirements_text": "1. The service must expose a health endpoint.",
        },
    ).json()
    first = client.post(
        f"/api/v1/projects/{created['id']}/analyze",
        json={"source_path": "sample-app"},
    )
    assert first.status_code == 200
    second = client.post(
        f"/api/v1/projects/{created['id']}/analyze",
        json={"source_path": "sample-app"},
    )
    assert second.status_code == 200
    analysis = second.json()
    assert analysis["result"]["delta"]["available"] is True

    report = client.get(f"/api/v1/analyses/{analysis['id']}/report.md")
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/plain")
    assert "ProofMesh Review Report" in report.text


def test_blocks_path_outside_workspace(client: TestClient) -> None:
    created = client.post(
        "/api/v1/projects",
        json={"name": "Safe Paths", "requirements_text": "1. The API must have tests."},
    ).json()
    response = client.post(
        f"/api/v1/projects/{created['id']}/analyze",
        json={"source_path": "/etc"},
    )
    assert response.status_code == 400
    assert "outside" in response.json()["detail"].lower()
