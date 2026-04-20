import asyncio
import logging
import uuid
from time import perf_counter
from fastapi import APIRouter, Request, Depends, UploadFile, File, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from slowapi import Limiter
from slowapi.util import get_remote_address
from httpx import AsyncClient
from asyncio import timeout as asyncio_timeout

from ..schemas.response import AnalysisResponse
from ..schemas.analysis_params import PageParam, PerPageParam, RecordIdParam
from ..core.exceptions import DomainError
from ..services.forense import analyze_image
from ..services.pocketbase_service import (
    authenticate_user,
    get_or_create_subscription,
    deduct_credit,
    save_analysis_log,
    get_user_analyses,
    delete_analysis_record,
)

# Sprint 1: Sistema Multi-Agentes CrewAI
from crew.forensic_crew import run_forensic_crew

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Análise"])

# Configura o Limiter baseado no IP da requisição
limiter = Limiter(key_func=get_remote_address)

# Configura o Bearer Token no Swagger
security = HTTPBearer()


@router.get("/credits")
async def get_credits(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Retorna os créditos atuais do usuário (cria ou reseta se necessário)."""
    t0 = perf_counter()
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        try:
            user_id = await authenticate_user(client, authorization)
            _, plan, credits_left, reports_left = await get_or_create_subscription(
                client, user_id, authorization
            )
            elapsed_ms = (perf_counter() - t0) * 1000
            logger.info("perf.get_credits total_ms=%.2f", elapsed_ms)
            return {
                "credits_left": credits_left,
                "reports_left": reports_left,
                "plan": plan,
            }
        except DomainError:
            raise
        except Exception:
            logger.exception("analysis.get_credits_error")
            raise DomainError(
                code="ANALYSIS_CREDITS_FETCH_FAILED",
                message="Erro interno ao carregar os créditos do usuário.",
                status_code=500,
            )


@router.get("/history")
async def get_history(
    page: PageParam = 1,
    per_page: PerPageParam = 10,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """Retorna o histórico de análises do usuário autenticado (paginado)."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        try:
            user_id = await authenticate_user(client, authorization)
            data = await get_user_analyses(
                client, user_id, page=page, per_page=per_page
            )
            return data
        except DomainError:
            raise
        except Exception:
            logger.exception("analysis.get_history_error")
            raise DomainError(
                code="ANALYSIS_HISTORY_FETCH_FAILED",
                message="Erro interno ao carregar o histórico de análises.",
                status_code=500,
            )


@router.delete("/history/{record_id}")
async def delete_history_item(
    record_id: RecordIdParam, credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Exclui um registro do histórico do usuário."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        try:
            user_id = await authenticate_user(client, authorization)
            await delete_analysis_record(client, user_id, record_id)
            return {"message": "Registro excluído com sucesso."}
        except DomainError:
            raise
        except Exception:
            logger.exception("analysis.delete_history_item_error record_id=%s", record_id)
            raise DomainError(
                code="ANALYSIS_RECORD_DELETE_FAILED",
                message="Erro interno ao excluir o registro de análise.",
                status_code=500,
            )


@router.post("/analyze", response_model=AnalysisResponse)
@limiter.limit("5/minute")
async def analyze_endpoint(
    request: Request,
    file: UploadFile = File(...),
    allow_screenshot: bool = Form(False),
    thumbnail: str = Form(""),
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> AnalysisResponse:
    """
    Endpoint principal de análise forense com imagem via Upload Direto.

    Aplica as regras Freemium integradas com PocketBase:
    - O endpoint é limitado a 5 requests por minuto por IP.
    - O usuário possui créditos diários. O reset é feito a cada 24 horas.
    - Autenticação e informações de crédito vêm do PocketBase.
    """
    if not file.content_type.startswith("image/"):
        raise DomainError(
            code="INPUT_INVALID_FILE_TYPE",
            message="O arquivo enviado não é uma imagem válida.",
            status_code=400,
        )

    t_total_start = perf_counter()
    authorization = f"Bearer {credentials.credentials}"
    timing_ms: dict[str, float] = {}

    async with AsyncClient(timeout=10.0) as client:
        # 1. Autenticar e obter user_id
        t_auth = perf_counter()
        user_id = await authenticate_user(client, authorization)
        timing_ms["auth"] = (perf_counter() - t_auth) * 1000

        # 2. Consultar assinatura e créditos do usuário
        t_subscription = perf_counter()
        sub_id, plan, credits_left, reports_left = await get_or_create_subscription(
            client, user_id, authorization
        )
        timing_ms["subscription"] = (perf_counter() - t_subscription) * 1000

        # 3. Executar análise forense (em thread separada para não bloquear o event loop)
        try:
            # Lê os bytes puros da memória
            t_read = perf_counter()
            if (
                getattr(file, "size", None) is not None
                and getattr(file, "size") > 100 * 1024 * 1024
            ):
                raise DomainError(
                    code="INPUT_FILE_TOO_LARGE",
                    message="Tamanho de arquivo excede o limite de 100MB.",
                    status_code=413,
                )
            image_bytes = await file.read()
            if len(image_bytes) > 100 * 1024 * 1024:
                raise DomainError(
                    code="INPUT_FILE_TOO_LARGE",
                    message="Tamanho de arquivo excede o limite de 100MB.",
                    status_code=413,
                )
            timing_ms["file_read"] = (perf_counter() - t_read) * 1000

            # Passa os bytes crus diretamente para o nosso motor calibrado
            t_forensic = perf_counter()
            try:
                async with asyncio_timeout(
                    90
                ):  # 90 second timeout for forensic analysis (larger images)
                    result = await asyncio.to_thread(
                        analyze_image, image_bytes, allow_screenshot
                    )
            except asyncio.TimeoutError:
                logger.error("Timeout na análise forense após 90s")
                raise DomainError(
                    code="ANALYSIS_TIMEOUT",
                    message="A análise está levando mais tempo que o esperado. A imagem pode ser muito grande ou o servidor está sobrecarregado. Tente uma imagem menor (até 10MB).",
                    status_code=504,
                )
            except Exception:
                logger.exception("analysis.forensic_processing_error")
                raise DomainError(
                    code="ANALYSIS_PROCESSING_FAILED",
                    message="Erro interno no processamento da imagem.",
                    status_code=500,
                )
            timing_ms["forensic"] = (perf_counter() - t_forensic) * 1000

            fake_score = result.get("fake_score", 0.0)
            classification = result.get("classification", "Incerto")
        except ValueError:
            logger.warning("analysis.invalid_input_image")
            raise DomainError(
                code="INPUT_INVALID_IMAGE",
                message="Imagem inválida ou corrompida.",
                status_code=400,
            )

        # Step removed: Confirmation flow is no longer used to improve performance.

        classificacao_origem = result.get("classificacao_origem")
        combined_verdict = result.get("combined_verdict", "")
        absolute_trigger = result.get("absolute_trigger")

        # Charge credits only for IA origin (Matrix 2D primary message)
        # Don't charge for "Foto Real" or "Origem Incerta"
        is_ia = (
            combined_verdict.startswith("Origem IA")
            or classificacao_origem == "Conteúdo Sintético (IA)"
            or classification == "IA Detectada"
            or classification == "IA com Edição"
            or absolute_trigger == "anatomy"
        )
        credit_used = False
        credit_message = "Não consumiu crédito (provável real/incerto)"

        # Definir Operation Key para idempotência
        operation_key = getattr(request.state, "request_id", None) or str(uuid.uuid4())

        # 4. Gerenciar créditos se IA detectada
        if is_ia:
            t_deduct = perf_counter()
            try:
                await deduct_credit(client, sub_id, authorization, operation_key=operation_key)
            except DomainError as de:
                # Transforma genérico insuff. credits numa mensagem polida pro Frontend
                if de.code == "INSUFFICIENT_CREDITS":
                    raise DomainError(
                        code="ANALYSIS_CREDITS_EXHAUSTED",
                        message="Limite diário gratuito de análises atingido. Compre créditos ou aguarde o reset amanhã.",
                        status_code=403,
                    )
                raise
            
            credits_left -= 1
            credit_used = True
            credit_message = "Crédito gasto"
            timing_ms["credit_deduct"] = (perf_counter() - t_deduct) * 1000

        ia_probability_percent = round(fake_score * 100, 1)

        # 5. CrewAI: Agentes Especialistas + Supervisor (Sprint 2)
        supervisor_explanation = None
        supervisor_confidence = None
        supervisor_justification = None
        agent_reports_data = None
        t_crew = perf_counter()
        try:
            async with asyncio_timeout(60):  # 60 second timeout for LLM
                verdict, agent_reports_data = await asyncio.to_thread(
                    run_forensic_crew, result, image_bytes
                )
            timing_ms["crew"] = (perf_counter() - t_crew) * 1000
            supervisor_explanation = verdict.explanation
            supervisor_confidence = verdict.confidence
            supervisor_justification = verdict.justification
        except asyncio.TimeoutError:
            timing_ms["crew"] = (perf_counter() - t_crew) * 1000
            logger.warning("CrewAI timeout - usando fallback de explicação")
        except Exception as e:
            timing_ms["crew"] = (perf_counter() - t_crew) * 1000
            logger.warning(f"CrewAI falhou (fallback ativo): {e}")

        # 6. Montar response tipado
        analysis_response = AnalysisResponse(
            ia_probability_percent=ia_probability_percent,
            classification_text=f"Probabilidade de IA: {ia_probability_percent}% - {classification}",
            classification=classification,
            received_size=result.get("received_size", ""),
            ela_score=result.get("ela_score", 0.0),
            prnu_var=result.get("prnu_var", 0.0),
            cfa_grad=result.get("cfa_grad", 0.0),
            ml_score=result.get("ml_score", 0.0),
            fake_score=fake_score,
            ela_heatmap_full=result.get("ela_heatmap_full", ""),
            # Fase 2: FFT com Hough + PRNU com Variância
            fft_heatmap=result.get("fft_heatmap", ""),
            fft_lines_count=result.get("fft_lines_count", 0),
            prnu_heatmap=result.get("prnu_heatmap", ""),
            fft_origin=result.get("fft_origin"),
            fft_tampering=result.get("fft_tampering"),
            ela_origin=result.get("ela_origin"),
            ela_tampering=result.get("ela_tampering"),
            # Fase 3: Matriz 2D
            source_score=result.get("source_score"),
            classificacao_origem=classificacao_origem,
            tampering_score=result.get("tampering_score"),
            classificacao_integridade=result.get("classificacao_integridade"),
            combined_verdict=result.get("combined_verdict"),
            combined_summary=result.get("combined_summary"),
            dominant_signals=result.get("dominant_signals"),
            suppressed_signals=result.get("suppressed_signals"),
            # Fase 4: Ferramentas Avançadas
            laplace_var=result.get("laplace_var"),
            laplace_anomaly_score=result.get("laplace_anomaly_score"),
            rotation_stress_score=result.get("rotation_stress_score"),
            export_like_score=result.get("export_like_score"),
            screenshot_roi_applied=result.get("screenshot_roi_applied"),
            screenshot_roi_reason=result.get("screenshot_roi_reason"),
            # Fase 6: Análise Estatística (Sprint 13)
            stat_kurtosis=result.get("stat_kurtosis"),
            stat_skewness=result.get("stat_skewness"),
            stat_entropy=result.get("stat_entropy"),
            lbp_variance=result.get("lbp_variance"),
            known_ai_signature=result.get("known_ai_signature"),
            upsell_message="Quer o relatório completo com PDF, heatmap em alta qualidade e análise técnica detalhada por apenas R$ 49,90? Clique aqui.",
            credits_remaining=credits_left,
            reports_remaining=reports_left,
            credit_used=credit_used,
            credit_message=credit_message,
            plan=plan,
            supervisor_explanation=supervisor_explanation,
            supervisor_confidence=supervisor_confidence,
            supervisor_justification=supervisor_justification,
            agent_reports=agent_reports_data,
            deepfake_score=result.get("deepfake_score", 0.0),
            deepfake_signals=result.get("deepfake_signals", []),
            deepfake_face_detected=result.get("deepfake_face_detected", False),
            is_screenshot=result.get("is_screenshot", False),
            requires_confirmation=False,
            screenshot_reason=result.get("screenshot_reason"),
            thumbnail=thumbnail,
        )

        # 7. Salvar log no banco (não é mais fire-and-forget, precisamos do ID para o PDF)
        t_persist = perf_counter()
        analysis_id = await save_analysis_log(
            client,
            user_id,
            analysis_response.model_dump(),
            is_ia,
            authorization,
            thumbnail,
        )
        timing_ms["persist"] = (perf_counter() - t_persist) * 1000
        analysis_response.analysis_id = analysis_id

    timing_ms["total"] = (perf_counter() - t_total_start) * 1000
    logger.info(
        "perf.analyze total_ms=%.2f auth_ms=%.2f sub_ms=%.2f read_ms=%.2f forense_ms=%.2f crew_ms=%.2f persist_ms=%.2f",
        timing_ms.get("total", 0.0),
        timing_ms.get("auth", 0.0),
        timing_ms.get("subscription", 0.0),
        timing_ms.get("file_read", 0.0),
        timing_ms.get("forensic", 0.0),
        timing_ms.get("crew", 0.0),
        timing_ms.get("persist", 0.0),
    )

    return analysis_response
