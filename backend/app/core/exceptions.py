from typing import Any


class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class ExternalServiceError(DomainError):
    def __init__(
        self,
        message: str = "Falha ao comunicar com serviço externo.",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="EXTERNAL_SERVICE_ERROR",
            message=message,
            status_code=502,
            details=details,
        )


class ForensicProcessingError(DomainError):
    def __init__(
        self,
        message: str = "Falha no processamento forense.",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="FORENSIC_PROCESSING_ERROR",
            message=message,
            status_code=500,
            details=details,
        )
