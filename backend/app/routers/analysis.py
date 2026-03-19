import asyncio
import logging
from fastapi import APIRouter, HTTPException, Request, Depends, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from slowapi import Limiter
from slowapi.util import get_remote_address
from httpx import AsyncClient

# Removido: from ..schemas.request import AnalysisRequest (Não usamos mais JSON para a imagem)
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
    file: UploadFile = File(...), # <-- A MÁGICA DO MULTIPART ACONTECE AQUI
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> AnalysisResponse:
    """
    Endpoint principal de análise forense com imagem via Upload Direto.

    Aplica as regras Freemium integradas com PocketBase:
    - O endpoint é limitado a 5 requests por minuto por IP.
    - O usuário possui créditos diários. O reset é feito a cada 24 horas.
    - Autenticação e informações de crédito vêm do PocketBase.
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="O arquivo enviado não é uma imagem válida.")

    authorization = f"Bearer {credentials.credentials}"

    async with AsyncClient(timeout=10.0) as client:
        # 1. Autenticar e obter user_id
        user_id = await authenticate_user(client, authorization)

        # 2. Consultar créditos do usuário
        credit_id, credits_left = await get_or_create_credits(client, user_id, authorization)

        # 3. Executar análise forense (em thread separada para não bloquear o event loop)
        try:
            # Lê os bytes puros da memória
            image_bytes = await file.read()
            
            # Passa os bytes crus diretamente para o nosso motor calibrado
            result = await asyncio.to_thread(analyze_image, image_bytes)
            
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

        # 5. Montar response tipado (Atualizado com as novas métricas físicas e ML)
        analysis_response = AnalysisResponse(
            ia_probability_percent=ia_probability_percent,
            classification_text=f"Probabilidade de IA: {ia_probability_percent}% - {classification}",
            classification=classification,
            received_size=result.get("received_size", ""),
            ela_score=result.get("ela_score", 0.0),
            prnu_var=result.get("prnu_var", 0.0),      # Nova estrela: Ruído de silício
            cfa_grad=result.get("cfa_grad", 0.0),      # Nova estrela: Interpolação de cor
            ml_score=result.get("ml_score", 0.0),      # Nova estrela: Confiança crua do ViT
            fake_score=fake_score,
            ela_heatmap_full=result.get("ela_heatmap_full", ""),
            upsell_message="Quer o relatório completo com PDF, heatmap em alta qualidade e análise técnica detalhada por apenas R$ 100,00? Clique aqui.",
            credits_remaining=credits_left,
            credit_used=credit_used,
            credit_message=credit_message,
        )

        # 6. Salvar log no banco (fire-and-forget, não bloqueia response)
        await save_analysis_log(client, user_id, analysis_response.model_dump(), is_ia, authorization)

    return analysis_response