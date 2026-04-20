import logging
import uuid
from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from .exceptions import DomainError

logger = logging.getLogger(__name__)


def _error_payload(
    *,
    request: Request,
    code: str,
    message: str,
    details: Any | None = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    payload: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": request_id,
        "detail": message,  # backward compatibility
    }
    if details is not None:
        payload["details"] = details
    return payload


def _status_code_to_code(status_code: int) -> str:
    return {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        402: "PAYMENT_REQUIRED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        413: "PAYLOAD_TOO_LARGE",
        422: "INPUT_VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_SERVER_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
        504: "GATEWAY_TIMEOUT",
    }.get(status_code, f"HTTP_{status_code}")


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    payload = _error_payload(
        request=request,
        code=exc.code,
        message=exc.message,
        details=exc.details,
    )
    return JSONResponse(status_code=exc.status_code, content=payload)


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Erro na requisição."
    details = None if isinstance(detail, str) else detail
    payload = _error_payload(
        request=request,
        code=_status_code_to_code(exc.status_code),
        message=message,
        details=details,
    )
    return JSONResponse(status_code=exc.status_code, content=payload)


async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    payload = _error_payload(
        request=request,
        code="INPUT_VALIDATION_ERROR",
        message="Dados de entrada inválidos.",
        details=exc.errors(),
    )
    return JSONResponse(status_code=422, content=payload)


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    payload = _error_payload(
        request=request,
        code="RATE_LIMIT_EXCEEDED",
        message="Limite de requisições excedido. Tente novamente em instantes.",
    )
    return JSONResponse(status_code=429, content=payload)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception request_id=%s", getattr(request.state, "request_id", "n/a"))
    payload = _error_payload(
        request=request,
        code="INTERNAL_SERVER_ERROR",
        message="Erro interno no servidor.",
    )
    return JSONResponse(status_code=500, content=payload)
