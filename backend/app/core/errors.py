"""Centralized, sanitized API exception handling."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("ai_universe.api")


def request_id_for(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details = []

        for error in exc.errors():
            details.append(
                {
                    "type": error.get("type"),
                    "loc": [
                        str(item)
                        for item in error.get("loc", [])
                    ],
                    "msg": error.get("msg"),
                }
            )

        request_id = request_id_for(request)

        return JSONResponse(
            status_code=422,
            content={
                "detail": details,
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": details,
                },
                "request_id": request_id,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        request_id = request_id_for(request)

        logger.error(
            "Unhandled API exception",
            extra={
                "request_id": request_id,
                "path": request.url.path,
                "method": request.method,
                "exception_type": type(exc).__name__,
            },
        )

        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error.",
                "error": {
                    "code": "internal_error",
                    "message": "Internal server error.",
                },
                "request_id": request_id,
            },
        )
