"""Health check response schema."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Safe service health status payload without exposing secrets."""

    status: Literal["ok"] = Field(default="ok", description="Overall API health status")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Semantic API version")
    environment: str = Field(..., description="Deployment environment label")
    timestamp: datetime = Field(..., description="Current UTC timestamp")
    database_configured: bool = Field(
        ...,
        description="Whether a DATABASE_URL environment variable is present",
    )
    database_status: Literal["not_configured", "configured_not_checked"] = Field(
        ...,
        description="Database readiness indicator (no live query in Phase 1)",
    )
