from pydantic import BaseModel, Field


class AnalysisRequest(BaseModel):
    """Schema de entrada para o endpoint de análise forense."""
    image_base64: str = Field(
        ...,
        max_length=10_000_000,  # ~7.5MB de imagem real (base64 = +33%)
        description="String em base64 da imagem para análise forense. Não inclua o prefixo 'data:image/...;base64,'",
        examples=[
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        ]
    )
