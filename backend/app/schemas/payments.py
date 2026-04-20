import re

from pydantic import BaseModel, Field, field_validator


class PaymentRequest(BaseModel):
    cpf_cnpj: str | None = Field(
        default=None, description="CPF/CNPJ somente com dígitos ou formatado."
    )

    @field_validator("cpf_cnpj")
    @classmethod
    def validate_cpf_cnpj(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        digits = re.sub(r"\D", "", value)
        if len(digits) not in {11, 14}:
            raise ValueError("CPF/CNPJ deve conter 11 ou 14 dígitos.")
        return digits
