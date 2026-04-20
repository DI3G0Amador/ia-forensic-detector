from typing import Annotated

from fastapi import Path, Query


RecordIdParam = Annotated[
    str,
    Path(
        min_length=5,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="ID do registro no PocketBase.",
    ),
]

AnalysisIdParam = Annotated[
    str,
    Path(
        min_length=5,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="ID da análise no PocketBase.",
    ),
]

PackIdParam = Annotated[
    str,
    Path(
        min_length=2,
        max_length=40,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="ID do pacote de crédito.",
    ),
]

PlanIdParam = Annotated[
    str,
    Path(
        min_length=2,
        max_length=40,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="ID do plano de assinatura.",
    ),
]

PageParam = Annotated[int, Query(1, ge=1, description="Página (base 1).")]
PerPageParam = Annotated[
    int, Query(10, ge=1, le=100, description="Itens por página (máximo 100).")
]
