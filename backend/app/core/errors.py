"""Centralized error handling: every error is {"error": {code, message, request_id, details}}."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common import ErrorBody, ErrorResponse

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Domain/application error with an HTTP status and a stable machine code."""

    def __init__(self, status_code: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(404, "not_found", message, details)


class ValidationAppError(AppError):
    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(422, code, message, details)


class NoDataError(AppError):
    """The provider answered, but returned no usable observations for the request."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(404, "no_data", message, details)


class ProviderError(AppError):
    """Upstream provider failed (HTTP error, malformed payload, network error)."""

    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(502, code, message, details)


class ProviderTimeoutError(AppError):
    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(504, "provider_timeout", message, details)


class ProviderNotConfiguredError(AppError):
    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(503, "provider_not_configured", message, details)


_HTTP_CODES = {400: "bad_request", 404: "not_found", 405: "method_not_allowed"}


def _respond(request: Request, status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            request_id=getattr(request.state, "request_id", None),
            details=details,
        )
    )
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return _respond(request, exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ]
        return _respond(request, 422, "validation_error", "Request validation failed", details)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        return _respond(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        # ServerErrorMiddleware creates this response outside CORSMiddleware, so
        # mirror its exact-origin decision for browser-readable 500 envelopes.
        response = _respond(request, 500, "internal_error", "Internal server error")
        origin = request.headers.get("origin")
        if origin in request.app.state.settings.frontend_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Expose-Headers"] = "X-Request-ID"
            response.headers["Vary"] = "Origin"
        # Never leak internals to the client.
        return response
