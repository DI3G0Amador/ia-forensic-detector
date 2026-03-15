import asyncio
import logging
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from slowapi import Limiter
from slowapi.util import get_remote_address
from httpx import AsyncClient

from ..schemas.request import AnalysisRequest
from ..schemas.response import AnalysisResponse
from ..services.forense import analyze_image
from ..services.pocketbase_service import (
    authenticate_user,
    get_or_create_credits,
    deduct_credit,
    save_analysis_log,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Análise"])

# Configura o Limiter baseado no IP da requisição
limiter = Limiter(key_func=get_remote_address)

# Configura o Bearer Token no Swagger
security = HTTPBearer()

@router.get("/credits")
async def get_credits(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Retorna os créditos atuais do usuário (cria ou reseta se necessário)."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        try:
            user_id = await authenticate_user(client, authorization)
            _, credits_left = await get_or_create_credits(client, user_id, authorization)
            return {"credits_left": credits_left}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze", response_model=AnalysisResponse)
@limiter.limit("5/minute")
async def analyze_endpoint(
    request: Request,
    analysis_request: AnalysisRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> AnalysisResponse:
    """
    Endpoint principal de análise forense com imagem.

    Aplica as regras Freemium integradas com PocketBase:
    - O endpoint é limitado a 5 requests por minuto por IP.
    - O usuário possui créditos diários. O reset é feito a cada 24 horas.
    - Autenticação e informações de crédito vêm do PocketBase.
    """
    authorization = f"Bearer {credentials.credentials}"

    async with AsyncClient(timeout=10.0) as client:
        # 1. Autenticar e obter user_id
        user_id = await authenticate_user(client, authorization)

        # 2. Consultar créditos do usuário
        credit_id, credits_left = await get_or_create_credits(client, user_id, authorization)

        # 3. Executar análise forense (em thread separada para não bloquear o event loop)
        try:
            result = await asyncio.to_thread(analyze_image, analysis_request.image_base64)
            fake_score = result.get("fake_score", 0.0)
            classification = result.get("classification", "Incerto")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        is_ia = (classification == "Provável IA")
        credit_used = False
        credit_message = "Não consumiu crédito (provável real/incerto)"

        # 4. Gerenciar créditos se IA detectada
        if is_ia:
            if credits_left <= 0:
                raise HTTPException(
                    status_code=403,
                    detail="Limite diário gratuito de análises atingido. Compre créditos ou aguarde o reset amanhã."
                )
            credits_left -= 1
            credit_used = True
            credit_message = "Crédito gasto"
            await deduct_credit(client, credit_id, credits_left, authorization)

        ia_probability_percent = round(fake_score * 100, 1)

        # 5. Montar response tipado
        analysis_response = AnalysisResponse(
            ia_probability_percent=ia_probability_percent,
            classification_text=f"Probabilidade de IA: {ia_probability_percent}% - {classification}",
            classification=classification,
            received_size=result.get("received_size", ""),
            brightness_avg=result.get("brightness_avg", 0.0),
            brightness_var=result.get("brightness_var", 0.0),
            ela_score=result.get("ela_score", 0.0),
            entropy_approx=result.get("entropy_approx", 0.0),
            fft_score=result.get("fft_score", 0.0),
            fake_score=fake_score,
            ela_heatmap_full=result.get("ela_heatmap_full"),
            ela_heatmap_base64=result.get("ela_heatmap_base64"),
            upsell_message="Quer o relatório completo com PDF, heatmap em alta qualidade e análise técnica detalhada por apenas R$ 100,00? Clique aqui.",
            credits_remaining=credits_left,
            credit_used=credit_used,
            credit_message=credit_message,
        )

        # 6. Salvar log no banco (fire-and-forget, não bloqueia response)
        await save_analysis_log(client, user_id, analysis_response.model_dump(), is_ia, authorization)

    return analysis_response
