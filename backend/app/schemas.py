from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160, examples=["Campus Delivery Capstone"])
    requirements_text: str = Field(
        default="",
        max_length=50_000,
        examples=["1. Users can register.\n2. The API must have automated tests."],
    )


class ProjectRead(BaseModel):
    id: str
    name: str
    requirements_text: str
    source_path: str | None
    created_at: datetime
    updated_at: datetime
    latest_analysis_id: str | None = None


class AnalyzeRequest(BaseModel):
    source_path: str = Field(
        min_length=1,
        max_length=1000,
        examples=["/workspace/examples/vulnerable-sample-app"],
    )


class AnalysisRead(BaseModel):
    id: str
    project_id: str
    source_path: str
    created_at: datetime
    result: dict[str, Any]


class ProjectWithAnalysis(BaseModel):
    project: ProjectRead
    analysis: AnalysisRead
