from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str = Field(..., description="Código estável de erro para o cliente.")
    message: str = Field(..., description="Mensagem amigável e segura.")
    request_id: str = Field(..., description="ID único da requisição para rastreio.")
    details: Any | None = Field(
        default=None, description="Detalhes opcionais e não sensíveis de validação."
    )
    detail: str = Field(
        ..., description="Compatibilidade legada com clientes que leem apenas `detail`."
    )
