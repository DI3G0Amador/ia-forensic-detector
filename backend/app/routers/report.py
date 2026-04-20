from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from httpx import AsyncClient
import json
import logging
import uuid

logger = logging.getLogger(__name__)

from ..services.pocketbase_service import (
    POCKETBASE_URL,
    _get_admin_token,
    deduct_report_credit,
)
from ..services.pdf_service import generate_forensic_pdf
from ..schemas.analysis_params import AnalysisIdParam
from ..core.exceptions import DomainError

router = APIRouter(tags=["Relatórios"])
security = HTTPBearer()


@router.get("/{analysis_id}/download")
async def download_report(
    request: Request,
    analysis_id: AnalysisIdParam,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """
    Busca os dados de uma análise no PocketBase e gera o PDF do laudo.
    """
    authorization = f"Bearer {credentials.credentials}"
    logger.info("report.download.start analysis_id=%s", analysis_id)

    async with AsyncClient(timeout=10.0) as client:
        # 1. Buscar a análise no PocketBase
        admin_token = await _get_admin_token(client)
        resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{analysis_id}",
            headers={"Authorization": admin_token},
        )

        if resp.status_code == 404:
            raise DomainError(
                code="REPORT_NOT_FOUND",
                message="Laudo não encontrado.",
                status_code=404,
            )
        resp.raise_for_status()

        analysis_data = resp.json()
        user_id_owner = analysis_data.get("user")

        # 2. Verificar Permissão (Assinatura ou Compra Avulsa)
        from .analysis import authenticate_user
        from ..services.pocketbase_service import get_or_create_subscription

        authenticated_user_id = await authenticate_user(client, authorization)
        if authenticated_user_id != user_id_owner:
            logger.warning(
                "report.download.forbidden analysis_id=%s request_user=%s owner_user=%s",
                analysis_id,
                authenticated_user_id,
                user_id_owner,
            )
            raise DomainError(
                code="REPORT_FORBIDDEN",
                message="Este laudo não pertence a você.",
                status_code=403,
            )

        # Buscar plano atual
        sub_id, plan, _, reports_left = await get_or_create_subscription(
            client, authenticated_user_id, authorization
        )

        should_consume_report_credit = False

        # Se não for plano ilimitado (Advanced/Pro), verificar compra avulsa ou saldo de créditos
        if plan not in ["advanced", "pro"]:
            # 1. Verificar se já existe uma compra individual PAGA para este laudo específico
            purchase_check = await client.get(
                f"{POCKETBASE_URL}/api/collections/purchases/records",
                params={
                    "filter": f'user="{authenticated_user_id}" && target_id="{analysis_id}" && status="paid"'
                },
                headers={"Authorization": admin_token},
            )

            has_specific_purchase = (
                purchase_check.is_success and purchase_check.json().get("items")
            )

            if not has_specific_purchase:
                # 2. Se não comprou avulso, verificar se tem saldo de "Reports" na assinatura
                if reports_left > 0:
                    should_consume_report_credit = True
                else:
                    # 3. Sem plano, sem compra avulsa e sem saldo -> Bloquear
                    logger.warning(
                        "report.download.blocked_no_report_credit analysis_id=%s user_id=%s plan=%s reports_left=%s",
                        analysis_id,
                        authenticated_user_id,
                        plan,
                        reports_left,
                    )
                    raise DomainError(
                        code="REPORT_PAYMENT_REQUIRED",
                        message="Este laudo exige assinatura Advanced/Pro, saldo de relatórios ou compra individual (R$ 49,90).",
                        status_code=402,
                    )

        result_json = analysis_data.get("result_json")
        try:
            if not result_json:
                result_json = {}
            elif isinstance(result_json, str):
                result_json = json.loads(result_json)
        except Exception as e:
            logger.error(
                "report.download.invalid_result_json analysis_id=%s err=%s raw=%s",
                analysis_id,
                e,
                str(result_json)[:300],
            )
            raise DomainError(
                code="REPORT_INVALID_DATA",
                message="Dados da análise inválidos para gerar o PDF.",
                status_code=500,
            )

        # Inserir o ID da análise nos dados para o PDF
        result_json["analysis_id"] = analysis_id

        # 3. Gerar o PDF
        try:
            pdf_bytes = generate_forensic_pdf(result_json)

            if should_consume_report_credit:
                operation_key = getattr(request.state, "request_id", None) or str(uuid.uuid4())
                try:
                    await deduct_report_credit(client, sub_id, operation_key=operation_key)
                    logger.info(
                        "report.download.credit_consumed analysis_id=%s user_id=%s reports_before=%s reports_after=%s",
                        analysis_id,
                        authenticated_user_id,
                        reports_left,
                        reports_left - 1,
                    )
                except Exception as e:
                    logger.error(
                        "report.download.credit_consume_error analysis_id=%s user_id=%s err=%s",
                        analysis_id,
                        authenticated_user_id,
                        e,
                    )
                    raise DomainError(
                        code="REPORT_CREDIT_CONSUME_FAILED",
                        message="Erro ao processar consumo de crédito.",
                        status_code=500,
                    )

            logger.info(
                "report.download.success analysis_id=%s user_id=%s plan=%s reports_left_before=%s",
                analysis_id,
                authenticated_user_id,
                plan,
                reports_left,
            )

            return Response(
                content=bytes(pdf_bytes),
                media_type="application/pdf",
                headers={
                    "Content-Disposition": f"attachment; filename=laudo_forense_{analysis_id}.pdf"
                },
            )
        except Exception as e:
            logger.exception(
                "report.download.pdf_generation_error analysis_id=%s err=%s",
                analysis_id,
                e,
            )
            raise DomainError(
                code="REPORT_GENERATION_FAILED",
                message="Erro interno no servidor.",
                status_code=500,
            )
