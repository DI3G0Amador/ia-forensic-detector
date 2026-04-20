from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from app.core.error_handlers import (
    domain_error_handler,
    http_exception_handler,
    request_validation_exception_handler,
    unhandled_exception_handler,
)
from app.core.exceptions import DomainError


def build_test_app() -> FastAPI:
    app = FastAPI()
    app.add_exception_handler(DomainError, domain_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    @app.get("/domain")
    async def raise_domain() -> None:
        raise DomainError(
            code="AUTH_INVALID_TOKEN",
            message="Token inválido ou expirado.",
            status_code=401,
        )

    @app.get("/http")
    async def raise_http() -> None:
        raise HTTPException(status_code=404, detail="Recurso não encontrado.")

    @app.get("/validation")
    async def validation(page: int = Query(..., ge=1)) -> dict:
        return {"page": page}

    return app


def test_domain_error_contract() -> None:
    client = TestClient(build_test_app())
    response = client.get("/domain")
    body = response.json()
    assert response.status_code == 401
    assert body["code"] == "AUTH_INVALID_TOKEN"
    assert body["message"] == "Token inválido ou expirado."
    assert body["detail"] == "Token inválido ou expirado."
    assert "request_id" in body


def test_http_error_contract() -> None:
    client = TestClient(build_test_app())
    response = client.get("/http")
    body = response.json()
    assert response.status_code == 404
    assert body["code"] == "NOT_FOUND"
    assert body["message"] == "Recurso não encontrado."
    assert body["detail"] == "Recurso não encontrado."
    assert "request_id" in body


def test_validation_error_contract() -> None:
    client = TestClient(build_test_app())
    response = client.get("/validation?page=0")
    body = response.json()
    assert response.status_code == 422
    assert body["code"] == "INPUT_VALIDATION_ERROR"
    assert body["message"] == "Dados de entrada inválidos."
    assert isinstance(body.get("details"), list)
    assert "request_id" in body
