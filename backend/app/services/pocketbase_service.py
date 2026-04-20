"""
Serviço dedicado para comunicação com o PocketBase.
"""

import json
import logging
import asyncio
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from httpx import AsyncClient, HTTPStatusError

from ..core.config import settings
from ..core.exceptions import DomainError
from ..core.retry import with_retry

logger = logging.getLogger(__name__)

# Controle de Concorrência e Idempotência
_CREDIT_LOCKS: dict[str, asyncio.Lock] = {}


def _get_credit_lock(sub_id: str) -> asyncio.Lock:
    if sub_id not in _CREDIT_LOCKS:
        _CREDIT_LOCKS[sub_id] = asyncio.Lock()
    return _CREDIT_LOCKS[sub_id]


class IdempotencyCache:
    def __init__(self, ttl_seconds: int = 3600, max_size: int = 5000):
        self.cache: OrderedDict[str, float] = OrderedDict()
        self.in_flight: set[str] = set()
        self.ttl = ttl_seconds
        self.max_size = max_size
        self.lock = asyncio.Lock()

    def _prune_locked(self) -> None:
        now = time.time()
        expired_keys = [
            key for key, timestamp in self.cache.items() if now - timestamp >= self.ttl
        ]
        for key in expired_keys:
            self.cache.pop(key, None)

        while len(self.cache) > self.max_size:
            self.cache.popitem(last=False)

    async def claim(self, key: str) -> bool:
        if not key:
            return True
        async with self.lock:
            self._prune_locked()
            if key in self.cache or key in self.in_flight:
                return False
            self.in_flight.add(key)
            return True

    async def complete(self, key: str) -> None:
        if not key:
            return
        async with self.lock:
            self.in_flight.discard(key)
            self.cache[key] = time.time()
            self.cache.move_to_end(key)
            self._prune_locked()

    async def release(self, key: str) -> None:
        if not key:
            return
        async with self.lock:
            self.in_flight.discard(key)

    async def clear(self) -> None:
        async with self.lock:
            self.cache.clear()
            self.in_flight.clear()

_PROCESSED_OPS = IdempotencyCache()

POCKETBASE_URL = settings.POCKETBASE_URL
PB_ADMIN_EMAIL = settings.POCKETBASE_ADMIN_EMAIL
PB_ADMIN_PASSWORD = settings.POCKETBASE_ADMIN_PASSWORD

_admin_token = None
_admin_token_expiry = None


@with_retry()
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


@with_retry()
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


@with_retry()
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


@with_retry()
async def deduct_credit(
    client: AsyncClient, sub_id: str, authorization: str, operation_key: str | None = None
) -> None:
    """Consome 1 crédito da assinatura do usuário com atomicidade garantida."""
    dedupe_key = f"credits_{operation_key}" if operation_key else None
    if dedupe_key and not await _PROCESSED_OPS.claim(dedupe_key):
        logger.info("deduct_credit duplicado/ignorado para operation_key=%s", operation_key)
        return

    try:
        admin_token = await _get_admin_token(client)
        lock = _get_credit_lock(sub_id)

        async with lock:
            sub_response = await client.get(
                f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                headers={"Authorization": admin_token},
            )
            sub_response.raise_for_status()
            sub_data = sub_response.json()
            current_credits = sub_data.get("credits_remaining", 0)

            if current_credits <= 0:
                raise DomainError(
                    code="INSUFFICIENT_CREDITS",
                    message="Você não possui créditos suficientes.",
                    status_code=403,
                )

            resp = await client.patch(
                f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                json={"credits_remaining": current_credits - 1},
                headers={"Authorization": admin_token, "Content-Type": "application/json"},
            )
            resp.raise_for_status()
    except Exception:
        if dedupe_key:
            await _PROCESSED_OPS.release(dedupe_key)
        raise
    else:
        if dedupe_key:
            await _PROCESSED_OPS.complete(dedupe_key)


@with_retry()
async def deduct_report_credit(
    client: AsyncClient, sub_id: str, operation_key: str | None = None
) -> None:
    """Consome 1 crédito de relatório da conta do usuário com atomicidade (Requer Admin)."""
    dedupe_key = f"report_{operation_key}" if operation_key else None
    if dedupe_key and not await _PROCESSED_OPS.claim(dedupe_key):
        logger.info(
            "deduct_report_credit duplicado/ignorado para operation_key=%s",
            operation_key,
        )
        return

    try:
        admin_token = await _get_admin_token(client)
        lock = _get_credit_lock(sub_id)

        async with lock:
            sub_response = await client.get(
                f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                headers={"Authorization": admin_token},
            )
            sub_response.raise_for_status()
            sub_data = sub_response.json()
            reports_left = sub_data.get("reports_remaining", 0)

            if reports_left <= 0:
                raise DomainError(
                    code="INSUFFICIENT_REPORT_CREDITS",
                    message="Você não possui créditos de laudos premium.",
                    status_code=403,
                )

            resp = await client.patch(
                f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
                json={"reports_remaining": reports_left - 1},
                headers={"Authorization": admin_token, "Content-Type": "application/json"},
            )
            resp.raise_for_status()
    except Exception:
        if dedupe_key:
            await _PROCESSED_OPS.release(dedupe_key)
        raise
    else:
        if dedupe_key:
            await _PROCESSED_OPS.complete(dedupe_key)


@with_retry()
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
        logger.error("pocketbase.save_analysis_log_http_error user_id=%s status=%s body=%s", user_id, e.response.status_code, e.response.text)
        raise DomainError(
            code="ANALYSIS_LOG_PERSIST_FAILED",
            message="Erro interno ao salvar o resultado da análise.",
            status_code=500,
        )
    except Exception as e:
        logger.exception("pocketbase.save_analysis_log_error user_id=%s", user_id)
        raise DomainError(
            code="ANALYSIS_LOG_PERSIST_FAILED",
            message="Erro interno ao salvar o resultado da análise.",
            status_code=500,
        )


@with_retry()
async def get_user_analyses(client: AsyncClient, user_id: str, page: int = 1, per_page: int = 10) -> dict:
    """Busca o histórico de análises do usuário filtrado de forma nativa e segura no Database."""
    try:
        admin_token = await _get_admin_token(client)
        
        response = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            params={
                "filter": f'user="{user_id}"',
                "sort": "-created",
                "page": page,
                "perPage": per_page
            },
            headers={"Authorization": admin_token},
        )
        response.raise_for_status()
        return response.json()
    except HTTPStatusError as e:
        logger.warning(f"[HISTORY] Filter error (verificar PB versão). Fallback p/ memory fetch. err={e.response.text}")
        
        # Fallback (para quando PB v0.23 estiver ignorando query params)
        fallback_resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records",
            params={"perPage": 500},
            headers={"Authorization": admin_token},
        )
        fallback_resp.raise_for_status()
        all_items = fallback_resp.json().get("items", [])
        user_items = [i for i in all_items if i.get("user") == user_id]
        user_items.sort(key=lambda x: x.get("created", ""), reverse=True)
        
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
        logger.exception("pocketbase.get_user_analyses_error user_id=%s page=%s per_page=%s", user_id, page, per_page)
        raise DomainError(
            code="ANALYSIS_HISTORY_FETCH_FAILED",
            message="Erro interno ao carregar o histórico de análises.",
            status_code=500,
        )


@with_retry()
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
            raise DomainError(
                code="ANALYSIS_RECORD_FORBIDDEN",
                message="Você não tem permissão para excluir este registro.",
                status_code=403,
            )

        # Exclui definitivamente do banco
        delete_response = await client.delete(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{record_id}",
            headers={"Authorization": admin_token},
        )
        delete_response.raise_for_status()
        return True
    except HTTPStatusError as e:
        if e.response.status_code == 404:
            raise DomainError(
                code="ANALYSIS_RECORD_NOT_FOUND",
                message="Registro de análise não encontrado.",
                status_code=404,
            )
        logger.exception("pocketbase.delete_analysis_record_http_error record_id=%s user_id=%s", record_id, user_id)
        raise DomainError(
            code="ANALYSIS_RECORD_DELETE_FAILED",
            message="Erro interno ao excluir o registro de análise.",
            status_code=500,
        )
    except Exception as e:
        logger.exception("pocketbase.delete_analysis_record_error record_id=%s user_id=%s", record_id, user_id)
        raise DomainError(
            code="ANALYSIS_RECORD_DELETE_FAILED",
            message="Erro interno ao excluir o registro de análise.",
            status_code=500,
        )
