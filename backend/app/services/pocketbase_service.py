"""
Serviço dedicado para comunicação com o PocketBase.
"""
import json
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from httpx import AsyncClient, HTTPStatusError

from ..core.config import settings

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
    
    if _admin_token and _admin_token_expiry and agora < (_admin_token_expiry - timedelta(minutes=10)):
        return _admin_token
        
    try:
        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/_superusers/auth-with-password",
            json={"identity": PB_ADMIN_EMAIL, "password": PB_ADMIN_PASSWORD}
        )
        response.raise_for_status()
        data = response.json()
        _admin_token = data["token"]
        _admin_token_expiry = agora + timedelta(hours=1)
        return _admin_token
    except Exception as e:
        logger.error(f"Erro Crítico: Falha ao autenticar Backend como Admin no PocketBase: {e}")
        raise HTTPException(status_code=500, detail="Erro de configuração de segurança interna")


async def authenticate_user(client: AsyncClient, authorization: str) -> str:
    """Valida o token Bearer com o PocketBase e retorna o user_id."""
    try:
        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/users/auth-refresh",
            headers={"Authorization": authorization}
        )
        response.raise_for_status()
        user_data = response.json()
        return user_data["record"]["id"]
    except HTTPStatusError as e:
        if e.response.status_code == 401:
            raise HTTPException(status_code=401, detail="Token inválido ou expirado")
        raise HTTPException(status_code=400, detail="Erro ao autenticar usuário")
    except Exception:
        raise HTTPException(status_code=500, detail="Erro interno na comunicação de autenticação")


async def get_or_create_subscription(client: AsyncClient, user_id: str, authorization: str) -> tuple[str, str, int]:
    """
    Busca a assinatura (subscription) do usuário.
    Se não existir, cria uma no plano 'free' com 3 créditos.
    Retorna (subscription_id, plan_type, credits_remaining).
    """
    try:
        sub_response = await client.get(
            f"{POCKETBASE_URL}/api/collections/subscriptions/records",
            params={"filter": f'user="{user_id}"'},
            headers={"Authorization": authorization}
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
                    "expires_at": (agora + timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S.000Z")
                },
                headers={"Authorization": admin_token, "Content-Type": "application/json"}
            )
            create_response.raise_for_status()
            sub_record = create_response.json()
            return sub_record["id"], "free", 3

        sub_record = items[0]
        sub_id = sub_record["id"]
        plan_type = sub_record.get("plan_type", "free")
        credits_remaining = sub_record.get("credits_remaining", 0)

        # Lógica de Reset Diário para plano FREE (ou outros planos se desejado)
        # No plano FREE, resetamos para 3 créditos todo dia.
        # Pegamos a data da última atualização para saber se mudou o dia.
        updated_str = sub_record.get("updated", "")
        last_update = datetime.fromisoformat(updated_str.replace('Z', '+00:00'))
        
        if (agora - last_update).total_seconds() > 86400:
            if plan_type == "free":
                admin_token = await _get_admin_token(client)
                await client.patch(
                    f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                    json={"credits_remaining": 3},
                    headers={"Authorization": admin_token}
                )
                credits_remaining = 3

        return sub_id, plan_type, credits_remaining

    except Exception as e:
        logger.error(f"Erro ao gerenciar assinatura: {e}")
        raise HTTPException(status_code=500, detail="Erro ao sincronizar plano do usuário")

async def deduct_credit(client: AsyncClient, sub_id: str, credits_remaining: int, authorization: str) -> None:
    """Consome 1 crédito da assinatura do usuário."""
    admin_token = await _get_admin_token(client)
    await client.patch(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
        json={"credits_remaining": credits_remaining},
        headers={"Authorization": admin_token, "Content-Type": "application/json"}
    )


async def save_analysis_log(
    client: AsyncClient, user_id: str, analysis_response: dict, is_ia: bool, authorization: str
) -> None:
    """Salva o log da análise na coleção analyses do PocketBase (Requer Admin)."""
    try:
        admin_token = await _get_admin_token(client)
        response = await client.post(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            json={
                "user": user_id,
                "result_json": json.dumps(analysis_response),
                # Transformando o booleano 'is_ia' na classificação textual que o banco espera
                "classification": "Provável IA" if is_ia else "Provável Real",
            },
            headers={"Authorization": admin_token, "Content-Type": "application/json"}
        )
        response.raise_for_status()
        return response.json().get("id")
    except Exception as e:
        logger.warning(f"Falha ao salvar log de análise no PocketBase: {e}")
        return None