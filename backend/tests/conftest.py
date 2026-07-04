from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    app_dir = workspace / "sample-app"
    app_dir.mkdir()
    (app_dir / "app.py").write_text(
        "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/health')\ndef health(): return {'status':'ok'}\n",
        encoding="utf-8",
    )
    (app_dir / "test_app.py").write_text(
        "def test_health():\n    assert True\n",
        encoding="utf-8",
    )
    (app_dir / "docker-compose.yml").write_text(
        "services:\n  app:\n    image: example\n    healthcheck:\n      test: ['CMD', 'true']\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("PROOFMESH_WORKSPACE", str(workspace))

    # Re-import the app modules so their configuration and SQLAlchemy engine use this fixture's paths.
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            sys.modules.pop(module_name)
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
