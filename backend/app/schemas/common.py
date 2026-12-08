"""Shared response envelopes."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION: Literal["1"] = "1"

ServiceState = Literal["available", "not_implemented", "not_configured", "unavailable"]


class ApiModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ErrorBody(ApiModel):
    code: str
    message: str
    request_id: str | None = None
    details: Any = None


class ErrorResponse(ApiModel):
    error: ErrorBody
