"""Shared API response schemas."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured field-level validation error."""

    field: str = Field(..., description="Location of the invalid input field")
    message: str = Field(..., description="Human-readable validation message")


class ErrorResponse(BaseModel):
    """Standard safe error envelope returned by all exception handlers."""

    error_code: str = Field(..., description="Machine-readable error identifier")
    message: str = Field(..., description="Safe user-facing error summary")
    request_id: str = Field(..., description="Correlation request ID for log lookup")
    details: list[ErrorDetail] = Field(default_factory=list)
