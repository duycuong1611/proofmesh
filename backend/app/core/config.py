from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Runtime configuration kept deliberately small for an easy capstone setup."""

    app_name: str
    api_prefix: str
    database_url: str
    workspace: Path
    allowed_origins: list[str]
    max_files: int
    max_file_bytes: int
    enable_git_clone: bool
    demo_source_path: Path


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _project_root() -> Path:
    # backend/app/core/config.py -> project root is three parent directories up.
    return Path(__file__).resolve().parents[3]


def get_settings() -> Settings:
    project_root = _project_root()
    raw_workspace = os.getenv("PROOFMESH_WORKSPACE", str(project_root / "examples"))
    workspace = Path(raw_workspace).expanduser().resolve()
    demo_source_path = Path(
        os.getenv("DEMO_SOURCE_PATH", str(workspace / "vulnerable-sample-app"))
    ).expanduser().resolve()
    allowed_origins = [
        item.strip()
        for item in os.getenv(
            "ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if item.strip()
    ]
    return Settings(
        app_name="ProofMesh API",
        api_prefix="/api/v1",
        database_url=os.getenv("DATABASE_URL", "sqlite:///./proofmesh.db"),
        workspace=workspace,
        allowed_origins=allowed_origins,
        max_files=max(1, int(os.getenv("MAX_FILES", "500"))),
        max_file_bytes=max(1024, int(os.getenv("MAX_FILE_BYTES", "1048576"))),
        enable_git_clone=_as_bool(os.getenv("ENABLE_GIT_CLONE")),
        demo_source_path=demo_source_path,
    )


settings = get_settings()
