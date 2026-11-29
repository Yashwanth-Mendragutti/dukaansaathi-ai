from typing import Any, Literal
from pydantic import BaseModel, Field


class ValidationFinding(BaseModel):
    code: str
    severity: Literal["error", "clarification", "warning"]
    field: str
    message: str
    suggested_action: str
    blocks_confirmation: bool
    requires_acknowledgment: bool = False
    options: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: Any | None = None


class HealthResponse(BaseModel):
    status: str
    database: str
    version: str
