"""
Serviço dedicado para comunicação com o PocketBase.
"""

import json
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from httpx import AsyncClient, HTTPStatusError

from ..core.config import settings
from ..core.exceptions import DomainError

logger = logging.getLogger(__name__)

POCKETBASE_URL = settings.POCKETBASE_URL
PB_ADMIN_EMAIL = settings.POCKETBASE_ADMIN_EMAIL
PB_ADMIN_PASSWORD = settings.POCKETBASE_ADMIN_PASSWORD

_admin_token = None
_admin_token_expiry = None


async def _get_admin_token(client: AsyncClient) -> str:
    """Obtém ou renova dinamicamente o token de Administrador do PocketBase."""
    global _admin_token, _admin_token_expiry
    agora = datetime.now(timezone.utc)

    if (
        _admin_token
        and _admin_token_expiry
        and agora < (_admin_token_expiry - timedelta(minutes=10))
    ):
        return _admin_token

    # Tenta primeiro Superusers (v0.22+)
    try:
        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/_superusers/auth-with-password",
            json={"identity": PB_ADMIN_EMAIL, "password": PB_ADMIN_PASSWORD},
        )
        response.raise_for_status()
        data = response.json()
        _admin_token = data["token"]
        _admin_token_expiry = agora + timedelta(hours=1)
        return _admin_token
    except Exception:
        # Fallback para Admins (v0.21 e anteriores)
        try:
            response = await client.post(
                f"{POCKETBASE_URL}/api/admins/auth-with-password",
                json={"identity": PB_ADMIN_EMAIL, "password": PB_ADMIN_PASSWORD},
            )
            response.raise_for_status()
            data = response.json()
            _admin_token = data["token"]
            _admin_token_expiry = agora + timedelta(hours=1)
            return _admin_token
        except Exception as e:
            logger.error(
                f"Erro Crítico: Falha ao autenticar Backend como Admin (ambos os endpoints): {e}"
            )
            raise DomainError(
                code="POCKETBASE_ADMIN_AUTH_FAILED",
                message="Erro de configuração de segurança interna (Admin Auth).",
                status_code=500,
            )


async def authenticate_user(client: AsyncClient, authorization: str) -> str:
    """Valida o token Bearer com o PocketBase e retorna o user_id."""
    try:
        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/users/auth-refresh",
            headers={"Authorization": authorization},
        )
        response.raise_for_status()
        user_data = response.json()
        return user_data["record"]["id"]
    except HTTPStatusError as e:
        if e.response.status_code == 401:
            raise DomainError(
                code="AUTH_INVALID_TOKEN",
                message="Token inválido ou expirado.",
                status_code=401,
            )
        raise DomainError(
            code="AUTH_REFRESH_FAILED",
            message="Erro ao autenticar usuário.",
            status_code=400,
        )
    except Exception:
        raise DomainError(
            code="AUTH_INTERNAL_ERROR",
            message="Erro interno na comunicação de autenticação.",
            status_code=500,
        )


async def get_or_create_subscription(
    client: AsyncClient, user_id: str, authorization: str
) -> tuple[str, str, int, int]:
    """
    Busca a assinatura (subscription) do usuário.
    Se não existir, cria uma no plano 'free' com 3 créditos de análise e 0 de relatório.
    Retorna (subscription_id, plan_type, credits_remaining, reports_remaining).
    """
    try:
        sub_response = await client.get(
            f"{POCKETBASE_URL}/api/collections/subscriptions/records",
            params={"filter": f'user="{user_id}"'},
            headers={"Authorization": authorization},
        )
        sub_response.raise_for_status()
        sub_data = sub_response.json()
        items = sub_data.get("items", [])

        agora = datetime.now(timezone.utc)

        if not items:
            admin_token = await _get_admin_token(client)
            # Cria assinatura inicial plano FREE
            create_response = await client.post(
                f"{POCKETBASE_URL}/api/collections/subscriptions/records",
                json={
                    "user": user_id,
                    "plan_type": "free",
                    "credits_remaining": 3,
                    "reports_remaining": 0,
                    "instagram_analyses_remaining": 0,
                    "video_analyses_remaining": 0,
                    "expires_at": (agora + timedelta(days=365)).strftime(
                        "%Y-%m-%d %H:%M:%S.000Z"
                    ),
                },
                headers={
                    "Authorization": admin_token,
                    "Content-Type": "application/json",
                },
            )
            create_response.raise_for_status()
            sub_record = create_response.json()
            return sub_record["id"], "free", 3, 0

        sub_record = items[0]
        sub_id = sub_record["id"]
        plan_type = sub_record.get("plan_type", "free")
        credits_remaining = sub_record.get("credits_remaining", 0)
        reports_remaining = sub_record.get("reports_remaining", 0)

        # Lógica de Reset Diário exata APENAS para o plano FREE
        updated_str = sub_record.get("updated", "")

        if updated_str and plan_type == "free":
            last_update = datetime.fromisoformat(updated_str.replace("Z", "+00:00"))
            # Renova apenas se for um dia calendário diferente
            if last_update.date() < agora.date():
                admin_token = await _get_admin_token(client)
                await client.patch(
                    f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                    json={"credits_remaining": 3},
                    headers={"Authorization": admin_token},
                )
                credits_remaining = 3

        return sub_id, plan_type, credits_remaining, reports_remaining

    except Exception:
        logger.exception("pocketbase.get_or_create_subscription_error user_id=%s", user_id)
        raise DomainError(
            code="SUBSCRIPTION_INTERNAL_ERROR",
            message="Erro interno no servidor.",
            status_code=500,
        )


async def deduct_credit(
    client: AsyncClient, sub_id: str, credits_remaining: int, authorization: str
) -> None:
    """Consome 1 crédito da assinatura do usuário."""
    admin_token = await _get_admin_token(client)
    resp = await client.patch(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
        json={"credits_remaining": credits_remaining},
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )
    resp.raise_for_status()


async def deduct_report_credit(
    client: AsyncClient, sub_id: str, reports_remaining: int
) -> None:
    """Consome 1 crédito de relatório da conta do usuário (Requer Admin)."""
    admin_token = await _get_admin_token(client)
    resp = await client.patch(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
        json={"reports_remaining": reports_remaining},
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )
    resp.raise_for_status()


async def save_analysis_log(
    client: AsyncClient,
    user_id: str,
    analysis_response: dict,
    is_ia: bool,
    authorization: str,
    thumbnail: str = "",
) -> None:
    """Salva o log da análise na coleção analyses do PocketBase (Requer Admin)."""
    try:
        admin_token = await _get_admin_token(client)

        # Garantir que temos um dicionário (Pydantic model_dump ou dict copy)
        if hasattr(analysis_response, "model_dump"):
            save_data = analysis_response.model_dump()
        elif isinstance(analysis_response, dict):
            save_data = analysis_response.copy()
        else:
            save_data = {}

        # Remove campos de imagem base64 que pesam muito
        fields_to_clear = [
            "ela_heatmap_full",
            "ela_heatmap",
            "fft_heatmap",
            "prnu_heatmap",
            "original_image_base64",
        ]
        for field in fields_to_clear:
            if field in save_data:
                save_data[field] = ""

        # Limpa o campo 'evidence' dos agent_reports (base64 de imagem — pode ter vários MB por agente)
        if "agent_reports" in save_data and save_data["agent_reports"]:
            for agent in save_data["agent_reports"]:
                agent["evidence"] = (
                    None  # Remove imagem base64 para não estourar o banco
                )

        # Adiciona o thumbnail (imagem tiny ~3KB) para exibição no histórico
        if thumbnail:
            save_data["thumbnail"] = thumbnail

        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            json={
                "user": user_id,
                "result_json": json.dumps(save_data),
                # Transformando o booleano 'is_ia' na classificação textual que o banco espera
                "classification": "Provável IA" if is_ia else "Provável Real",
            },
            headers={"Authorization": admin_token, "Content-Type": "application/json"},
        )
        response.raise_for_status()
        return response.json().get("id")
    except HTTPStatusError as e:
        logger.error(f"HTTPStatusError PocketBase: {e.response.text}")
        return None
    except Exception as e:
        logger.error(f"Falha ao salvar log de análise no PocketBase: {e}")
        return None


async def get_user_analyses(client: AsyncClient, user_id: str, page: int = 1, per_page: int = 10) -> dict:
    """Busca o histórico de análises do usuário via admin token com paginação simulada (devido ao bug do PB v0.23)."""
    try:
        admin_token = await _get_admin_token(client)
        
        # GET simples sem filter (contorna bug de parâmetros de query no PocketBase v0.23)
        response = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            params={"perPage": 500},  # Busca os mais recentes de forma flexível sem quebrar com o filter
            headers={"Authorization": admin_token},
        )
        response.raise_for_status()
        
        all_items = response.json().get("items", [])
        
        # Filtra por user e ordena por data no Python (Fallback)
        user_items = [i for i in all_items if i.get("user") == user_id]
        user_items.sort(key=lambda x: x.get("created", ""), reverse=True)
        
        # Paginação in-memory para manter integridade com o novo array paginado do FrontEnd
        total_items = len(user_items)
        total_pages = (total_items + per_page - 1) // per_page if per_page > 0 else 1
        
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_items = user_items[start_idx:end_idx]
        
        return {
            "items": paginated_items,
            "totalItems": total_items,
            "page": page,
            "perPage": per_page,
            "totalPages": total_pages
        }
    except Exception as e:
        logger.error(f"[HISTORY] Erro: {e}")
        return {"items": [], "totalItems": 0, "page": page, "perPage": per_page, "totalPages": 0}


async def delete_analysis_record(
    client: AsyncClient, user_id: str, record_id: str
) -> bool:
    """Exclui um registro de análise do PocketBase (verifica que pertence ao usuário)."""
    try:
        admin_token = await _get_admin_token(client)
        # Verifica que o registro pertence ao usuário antes de excluir para evitar deleção indevida
        response = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{record_id}",
            headers={"Authorization": admin_token},
        )
        response.raise_for_status()
        record = response.json()

        if record.get("user") != user_id:
            logger.warning(
                f"Tentativa de deleção não autorizada do registro {record_id} pelo usuário {user_id}"
            )
            return False

        # Exclui definitivamente do banco
        delete_response = await client.delete(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{record_id}",
            headers={"Authorization": admin_token},
        )
        delete_response.raise_for_status()
        return True
    except Exception as e:
        logger.error(f"Falha ao excluir registro de análise {record_id}: {e}")
        return False
