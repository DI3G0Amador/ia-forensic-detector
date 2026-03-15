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


async def get_or_create_credits(client: AsyncClient, user_id: str, authorization: str) -> tuple[str, int]:
    """Consulta os créditos do usuário. Se não existir, cria um com 5 créditos."""
    try:
        credits_response = await client.get(
            f"{POCKETBASE_URL}/api/collections/credits/records",
            params={"filter": f'user="{user_id}"'},
            headers={"Authorization": authorization}
        )
        credits_response.raise_for_status()
        credits_data = credits_response.json()
        items = credits_data.get("items", [])

        agora = datetime.now(timezone.utc)

        if not items:
            admin_token = await _get_admin_token(client)
            create_response = await client.post(
                f"{POCKETBASE_URL}/api/collections/credits/records",
                json={
                    "user": user_id,
                    "credits_remaining": 5, # CORRIGIDO AQUI
                    "last_reset": agora.strftime("%Y-%m-%d %H:%M:%S.000Z")
                },
                headers={"Authorization": admin_token, "Content-Type": "application/json"}
            )
            create_response.raise_for_status()
            credit_record = create_response.json()
            return credit_record["id"], 5

        if len(items) > 1:
            raise HTTPException(status_code=500, detail="Múltiplos registros de créditos encontrados")

        credit_record = items[0]
        credit_id = credit_record["id"]
        credits_remaining = credit_record.get("credits_remaining", 0) # CORRIGIDO AQUI

        last_reset_str = credit_record.get("last_reset", "")
        try:
            if last_reset_str:
                last_reset = datetime.fromisoformat(last_reset_str.replace('Z', '+00:00'))
            else:
                last_reset = agora - timedelta(days=2)
        except ValueError:
            last_reset = agora - timedelta(days=2)

        if (agora - last_reset).total_seconds() > 86400:
            admin_token = await _get_admin_token(client)
            reset_response = await client.patch(
                f"{POCKETBASE_URL}/api/collections/credits/records/{credit_id}",
                json={
                    "credits_remaining": 5, # CORRIGIDO AQUI
                    "last_reset": agora.strftime("%Y-%m-%d %H:%M:%S.000Z")
                },
                headers={"Authorization": admin_token, "Content-Type": "application/json"}
            )
            reset_response.raise_for_status()
            credits_remaining = 5

        return credit_id, credits_remaining

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao consultar ou atualizar créditos: {str(e)}")


async def deduct_credit(client: AsyncClient, credit_id: str, credits_remaining: int, authorization: str) -> None:
    """Desconta 1 crédito do registro do usuário no PocketBase (Requer Admin)."""
    admin_token = await _get_admin_token(client)
    await client.patch(
        f"{POCKETBASE_URL}/api/collections/credits/records/{credit_id}",
        json={"credits_remaining": credits_remaining}, # CORRIGIDO AQUI
        headers={"Authorization": admin_token, "Content-Type": "application/json"}
    )


async def save_analysis_log(
    client: AsyncClient, user_id: str, analysis_response: dict, is_ia: bool, authorization: str
) -> None:
    """Salva o log da análise na coleção analyses do PocketBase (Requer Admin)."""
    try:
        admin_token = await _get_admin_token(client)
        await client.post(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            json={
                "user": user_id,
                "result_json": json.dumps(analysis_response),
                # Transformando o booleano 'is_ia' na classificação textual que o banco espera
                "classification": "Provável IA" if is_ia else "Provável Real",
            },
            headers={"Authorization": admin_token, "Content-Type": "application/json"}
        )
    except Exception as e:
        logger.warning(f"Falha ao salvar log de análise no PocketBase: {e}")