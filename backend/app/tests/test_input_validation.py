import pytest
from pydantic import ValidationError

from app.schemas.payments import PaymentRequest


def test_payment_request_accepts_valid_cpf() -> None:
    payload = PaymentRequest(cpf_cnpj="529.982.247-25")
    assert payload.cpf_cnpj == "52998224725"


def test_payment_request_accepts_valid_cnpj() -> None:
    payload = PaymentRequest(cpf_cnpj="11.222.333/0001-81")
    assert payload.cpf_cnpj == "11222333000181"


@pytest.mark.parametrize("invalid_value", ["123", "abc", "123456789012", ""])
def test_payment_request_rejects_invalid_document(invalid_value: str) -> None:
    if invalid_value == "":
        payload = PaymentRequest(cpf_cnpj=invalid_value)
        assert payload.cpf_cnpj is None
        return

    with pytest.raises(ValidationError):
        PaymentRequest(cpf_cnpj=invalid_value)
