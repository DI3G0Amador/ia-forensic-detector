import asyncio
from datetime import datetime, timedelta, timezone
import logging
import re

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from httpx import AsyncClient, HTTPStatusError

from ..core.config import settings
from ..core.exceptions import DomainError
from ..schemas.analysis_params import (
    AnalysisIdParam,
    PackIdParam,
    PageParam,
    PerPageParam,
    PlanIdParam,
)
from ..schemas.payments import PaymentRequest
from ..services.billing_catalog import get_catalog, get_pack, get_plan
from ..services.payment_service import AsaasService
from ..services.pocketbase_service import (
    POCKETBASE_URL,
    _get_admin_token,
    authenticate_user,
    get_or_create_subscription,
    _PROCESSED_OPS
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Pagamentos"])
security = HTTPBearer()

_PAYMENT_LOCKS: dict[str, asyncio.Lock] = {}

PAID_EVENTS = {"PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"}
PAID_STATUSES = {"RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH", "OVERDUE_RECEIVED"}


def _safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _normalize_document(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\D", "", str(value))


def _extract_asaas_error_message(raw: str) -> str:
    """Extrai mensagem amigável do payload de erro do Asaas."""
    import json

    try:
        data = json.loads(raw) if raw else {}
    except Exception:
        return raw[:240] if raw else "sem detalhes"

    if isinstance(data, dict):
        errors = data.get("errors")
        if isinstance(errors, list) and errors:
            first = errors[0]
            if isinstance(first, dict):
                msg = first.get("description") or first.get("message")
                if msg:
                    return str(msg)
            if isinstance(first, str):
                return first

        msg = data.get("message") or data.get("error")
        if msg:
            return str(msg)

    return raw[:240] if raw else "sem detalhes"


def _is_paid_event(event: str | None) -> bool:
    return bool(event and event in PAID_EVENTS)


def _is_paid_status(status: str | None) -> bool:
    return bool(status and status.upper() in PAID_STATUSES)


def _get_payment_lock(key: str) -> asyncio.Lock:
    if key not in _PAYMENT_LOCKS:
        _PAYMENT_LOCKS[key] = asyncio.Lock()
    return _PAYMENT_LOCKS[key]


async def _get_user_profile(client: AsyncClient, user_id: str) -> dict:
    admin_token = await _get_admin_token(client)
    resp = await client.get(
        f"{POCKETBASE_URL}/api/collections/users/records/{user_id}",
        headers={"Authorization": admin_token},
    )
    resp.raise_for_status()
    return resp.json()


async def _save_user_document(client: AsyncClient, user_id: str, cpf_cnpj: str) -> None:
    admin_token = await _get_admin_token(client)
    await client.patch(
        f"{POCKETBASE_URL}/api/collections/users/records/{user_id}",
        json={"cpf_cnpj": cpf_cnpj},
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )


async def _create_purchase(
    client: AsyncClient,
    user_id: str,
    purchase_type: str,
    amount: float,
    target_id: str,
) -> str:
    admin_token = await _get_admin_token(client)
    purchase_data = {
        "user": user_id,
        "type": purchase_type,
        "amount": amount,
        "status": "pending",
        "target_id": target_id,
    }
    pb_resp = await client.post(
        f"{POCKETBASE_URL}/api/collections/purchases/records",
        json=purchase_data,
        headers={"Authorization": admin_token},
    )
    if pb_resp.status_code >= 400:
        logger.error(f"Pocketbase 400: {pb_resp.text}")
    pb_resp.raise_for_status()
    return pb_resp.json()["id"]


async def _get_purchase_admin(client: AsyncClient, purchase_id: str) -> dict | None:
    admin_token = await _get_admin_token(client)
    purchase_resp = await client.get(
        f"{POCKETBASE_URL}/api/collections/purchases/records/{purchase_id}",
        headers={"Authorization": admin_token},
    )
    if purchase_resp.status_code == 404:
        return None
    purchase_resp.raise_for_status()
    return purchase_resp.json()


async def _set_purchase_status(
    client: AsyncClient, purchase_id: str, status: str
) -> None:
    admin_token = await _get_admin_token(client)
    await client.patch(
        f"{POCKETBASE_URL}/api/collections/purchases/records/{purchase_id}",
        json={"status": status},
        headers={"Authorization": admin_token},
    )


async def _apply_purchase_effects(client: AsyncClient, purchase: dict) -> None:
    user_id = purchase.get("user")
    purchase_type = purchase.get("type")
    target_id = purchase.get("target_id")

    if not isinstance(user_id, str) or not user_id:
        logger.warning("payments.process missing_user purchase=%s", purchase.get("id"))
        return

    if purchase_type == "credit_pack":
        if not isinstance(target_id, str) or not target_id:
            logger.warning(
                "payments.process missing_pack target purchase=%s", purchase.get("id")
            )
            return
        await _apply_credit_pack(client, user_id, target_id)
    elif purchase_type == "subscription_plan":
        if not isinstance(target_id, str) or not target_id:
            logger.warning(
                "payments.process missing_plan target purchase=%s", purchase.get("id")
            )
            return
        await _apply_subscription_plan(client, user_id, target_id)


async def _process_paid_purchase(client: AsyncClient, purchase_id: str) -> bool:
    """Processa compra paga com idempotencia por status final."""
    async with _get_payment_lock(purchase_id):
        purchase = await _get_purchase_admin(client, purchase_id)
        if not purchase:
            logger.warning("payments.process purchase_not_found purchase=%s", purchase_id)
            return False

        status = purchase.get("status")
        if status == "paid":
            logger.info("payments.process already_paid purchase=%s", purchase_id)
            return False

        await _apply_purchase_effects(client, purchase)
        await _set_purchase_status(client, purchase_id, "paid")

        logger.info(
            "payments.process applied purchase=%s user=%s type=%s target=%s",
            purchase_id,
            purchase.get("user"),
            purchase.get("type"),
            purchase.get("target_id"),
        )
        return True


async def _get_subscription_admin(client: AsyncClient, user_id: str) -> dict:
    admin_token = await _get_admin_token(client)
    sub_response = await client.get(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records",
        params={"filter": f'user="{user_id}"'},
        headers={"Authorization": admin_token},
    )
    sub_response.raise_for_status()
    items = sub_response.json().get("items", [])
    if items:
        return items[0]

    now = datetime.now(timezone.utc)
    create_response = await client.post(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records",
        json={
            "user": user_id,
            "plan_type": "free",
            "credits_remaining": 3,
            "reports_remaining": 0,
            "instagram_analyses_remaining": 0,
            "video_analyses_remaining": 0,
            "expires_at": (now + timedelta(days=365)).strftime(
                "%Y-%m-%d %H:%M:%S.000Z"
            ),
        },
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )
    create_response.raise_for_status()
    return create_response.json()


async def _attach_asaas_payment_id(
    client: AsyncClient, purchase_id: str, asaas_payment_id: str
) -> None:
    admin_token = await _get_admin_token(client)
    await client.patch(
        f"{POCKETBASE_URL}/api/collections/purchases/records/{purchase_id}",
        json={"asaas_payment_id": asaas_payment_id},
        headers={"Authorization": admin_token},
    )


async def _create_checkout_pix(
    client: AsyncClient,
    user_id: str,
    purchase_type: str,
    amount: float,
    target_id: str,
    description: str,
    cpf_cnpj_input: str | None = None,
    require_document: bool = True,
    persist_document: bool = False,
) -> dict:
    purchase_id = await _create_purchase(
        client, user_id, purchase_type, amount, target_id
    )

    user = await _get_user_profile(client, user_id)
    user_name = user.get("name") or user.get("email") or f"Usuario {user_id}"
    user_email = user.get("email")
    if not user_email:
        raise DomainError(
            code="PAYMENTS_USER_EMAIL_REQUIRED",
            message="Usuário sem e-mail para cobrança.",
            status_code=400,
        )

    profile_document = _normalize_document(
        user.get("cpf_cnpj") or user.get("cpfCnpj") or user.get("cpf")
    )
    request_document = _normalize_document(cpf_cnpj_input)
    cpf_cnpj = request_document or profile_document

    if require_document and not cpf_cnpj:
        raise DomainError(
            code="PAYMENTS_DOCUMENT_REQUIRED",
            message=(
                "Para gerar cobrança PIX é necessário CPF/CNPJ do cliente. "
                "Informe o CPF/CNPJ no checkout para continuar."
            ),
            status_code=400,
        )

    if persist_document and request_document:
        try:
            await _save_user_document(client, user_id, request_document)
        except Exception as e:
            logger.warning(
                "checkout.document_not_persisted user=%s err=%s",
                user_id,
                e,
            )

    customer_id = ""
    pix_data = None
    try:
        customer_id = await AsaasService.ensure_customer(
            client,
            user_id=user_id,
            name=user_name,
            email=user_email,
            cpf_cnpj=str(cpf_cnpj),
        )
        pix_data = await AsaasService.create_pix_payment(
            client,
            customer_id=customer_id,
            value=amount,
            description=description,
            external_reference=purchase_id,
        )
    except HTTPStatusError as e:
        body = e.response.text
        extracted = _extract_asaas_error_message(body)
        extracted_lower = extracted.lower()

        if customer_id and ("cpf" in extracted_lower or "cnpj" in extracted_lower):
            try:
                await AsaasService.update_customer_document(
                    client, customer_id, str(cpf_cnpj)
                )
                pix_data = await AsaasService.create_pix_payment(
                    client,
                    customer_id=customer_id,
                    value=amount,
                    description=description,
                    external_reference=purchase_id,
                )
                logger.info(
                    "checkout.retry_after_customer_document_update success user=%s purchase=%s customer=%s",
                    user_id,
                    purchase_id,
                    customer_id,
                )
            except Exception:
                pass

            if pix_data:
                await _attach_asaas_payment_id(
                    client, purchase_id, pix_data["payment_id"]
                )
                return {
                    "purchase_id": purchase_id,
                    "pix_payload": pix_data["payload"],
                    "pix_qr_code": pix_data["encoded_image"],
                    "amount": amount,
                }

        logger.error(
            "checkout.asaas_error user=%s purchase=%s status=%s body=%s",
            user_id,
            purchase_id,
            e.response.status_code,
            body,
        )
        raise DomainError(
            code="PAYMENTS_PIX_GATEWAY_FAILED",
            message="Falha ao gerar cobrança PIX no gateway de pagamento.",
            status_code=502,
        )
    except Exception as e:
        logger.error(
            "checkout.unexpected_error user=%s purchase=%s err=%s",
            user_id,
            purchase_id,
            e,
        )
        raise DomainError(
            code="PAYMENTS_PIX_INIT_FAILED",
            message="Falha ao iniciar cobrança PIX.",
            status_code=500,
        )

    await _attach_asaas_payment_id(client, purchase_id, pix_data["payment_id"])

    logger.info(
        "checkout.pix_created user=%s purchase=%s type=%s target=%s amount=%.2f asaas_payment_id=%s",
        user_id,
        purchase_id,
        purchase_type,
        target_id,
        amount,
        pix_data.get("payment_id"),
    )

    return {
        "purchase_id": purchase_id,
        "pix_payload": pix_data["payload"],
        "pix_qr_code": pix_data["encoded_image"],
        "amount": amount,
    }


async def _create_checkout_subscription(
    client: AsyncClient,
    user_id: str,
    purchase_type: str,
    amount: float,
    target_id: str,
    description: str,
    cpf_cnpj_input: str | None = None,
    require_document: bool = True,
    persist_document: bool = True,
) -> dict:
    purchase_id = await _create_purchase(
        client, user_id, purchase_type, amount, target_id
    )

    user = await _get_user_profile(client, user_id)
    user_name = user.get("name") or user.get("email") or f"Usuario {user_id}"
    user_email = user.get("email")
    if not user_email:
        raise DomainError(
            code="PAYMENTS_USER_EMAIL_REQUIRED",
            message="Usuário sem e-mail para cobrança.",
            status_code=400,
        )

    profile_document = _normalize_document(
        user.get("cpf_cnpj") or user.get("cpfCnpj") or user.get("cpf")
    )
    request_document = _normalize_document(cpf_cnpj_input)
    cpf_cnpj = request_document or profile_document

    if require_document and not cpf_cnpj:
        raise DomainError(
            code="PAYMENTS_DOCUMENT_REQUIRED",
            message=(
                "Para gerar assinatura é necessário CPF/CNPJ do cliente. "
                "Informe o documento no checkout para continuar."
            ),
            status_code=400,
        )

    if persist_document and request_document:
        try:
            await _save_user_document(client, user_id, request_document)
        except Exception as e:
            logger.warning("checkout_sub.doc_err user=%s err=%s", user_id, e)

    customer_id = ""
    sub_data = None
    try:
        customer_id = await AsaasService.ensure_customer(
            client,
            user_id=user_id,
            name=user_name,
            email=user_email,
            cpf_cnpj=str(cpf_cnpj),
        )
        sub_data = await AsaasService.create_subscription(
            client,
            customer_id=customer_id,
            value=amount,
            description=description,
            external_reference=purchase_id,
        )
    except HTTPStatusError as e:
        body = e.response.text
        extracted = _extract_asaas_error_message(body)
        raise DomainError(
            code="PAYMENTS_SUBSCRIPTION_GATEWAY_FAILED",
            message="Falha ao gerar assinatura PIX no gateway de pagamento.",
            status_code=502,
        )
    except Exception as e:
        logger.error("checkout_sub.unexpected err=%s", e)
        raise DomainError(
            code="PAYMENTS_SUBSCRIPTION_INIT_FAILED",
            message="Erro interno ao iniciar assinatura.",
            status_code=500,
        )

    payment_id = sub_data.get("payment_id")
    if payment_id:
        await _attach_asaas_payment_id(client, purchase_id, payment_id)

    return {
        "purchase_id": purchase_id,
        "subscription_id": sub_data.get("subscription_id"),
        "pix_payload": sub_data.get("payload"),
        "pix_qr_code": sub_data.get("encoded_image"),
        "amount": amount,
    }


async def _apply_credit_pack(client: AsyncClient, user_id: str, pack_id: str) -> None:
    pack = get_pack(pack_id)
    if not pack:
        return
    sub = await _get_subscription_admin(client, user_id)
    sub_id = sub["id"]
    credits_left = _safe_int(sub.get("credits_remaining"), 0)
    new_credits = credits_left + _safe_int(pack.get("credits"), 0)
    admin_token = await _get_admin_token(client)
    resp = await client.patch(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
        json={"credits_remaining": new_credits},
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )
    resp.raise_for_status()


async def _apply_subscription_plan(
    client: AsyncClient, user_id: str, plan_id: str
) -> None:
    plan = get_plan(plan_id)
    if not plan or plan_id == "free":
        return

    sub = await _get_subscription_admin(client, user_id)
    sub_id = sub["id"]
    admin_token = await _get_admin_token(client)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=30)

    patch = {
        "plan_type": plan_id,
        "credits_remaining": _safe_int(plan.get("credits_per_month"), 0),
        "reports_remaining": max(_safe_int(plan.get("reports_per_month"), 0), 0),
        "instagram_analyses_remaining": max(
            _safe_int(plan.get("instagram_per_month"), 0), 0
        ),
        "video_analyses_remaining": max(_safe_int(plan.get("videos_per_month"), 0), 0),
        "expires_at": expires.strftime("%Y-%m-%d %H:%M:%S.000Z"),
    }

    resp = await client.patch(
        f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
        json=patch,
        headers={"Authorization": admin_token, "Content-Type": "application/json"},
    )
    resp.raise_for_status()


@router.get("/catalog")
async def get_payment_catalog():
    return get_catalog()


@router.get("/me")
async def get_my_billing(credentials: HTTPAuthorizationCredentials = Depends(security)):
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)
        sub_id, plan, credits_left, reports_left = await get_or_create_subscription(
            client, user_id, authorization
        )

        admin_token = await _get_admin_token(client)
        sub_resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
            headers={"Authorization": admin_token},
        )
        sub_resp.raise_for_status()
        sub = sub_resp.json()

        expires_at = sub.get("expires_at")
        plan_info = get_plan(plan)
        next_amount = float(plan_info["price_monthly"]) if plan_info and plan != "free" else 0

        return {
            "plan": plan,
            "credits_left": credits_left,
            "reports_left": reports_left,
            "instagram_left": sub.get("instagram_analyses_remaining", 0),
            "videos_left": sub.get("video_analyses_remaining", 0),
            "expires_at": expires_at,
            "payment_method": "PIX",
            "next_billing_date": expires_at if plan != "free" else None,
            "next_billing_amount": next_amount,
        }


@router.get("/history")
async def get_payment_history(
    page: PageParam = 1,
    per_page: PerPageParam = 10,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """Lista as compras/cobranças do usuário."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)
        admin_token = await _get_admin_token(client)

        try:
            resp = await client.get(
                f"{POCKETBASE_URL}/api/collections/purchases/records",
                params={
                    "filter": f'user="{user_id}"',
                    "sort": "-created",
                    "page": page,
                    "perPage": per_page,
                },
                headers={"Authorization": admin_token},
            )
            resp.raise_for_status()
            payload = resp.json()
            user_items = payload.get("items", [])
            total_items = payload.get("totalItems", len(user_items))
            total_pages = payload.get("totalPages", 1)
        except HTTPStatusError as e:
            logger.warning(f"[PAYMENTS_HISTORY] Filter err. Fallback p/ memory fetch. err={e.response.text}")
            resp = await client.get(
                f"{POCKETBASE_URL}/api/collections/purchases/records",
                params={"perPage": 500},
                headers={"Authorization": admin_token},
            )
            resp.raise_for_status()
            all_items = resp.json().get("items", [])
            user_items = [i for i in all_items if i.get("user") == user_id]
            user_items.sort(key=lambda x: x.get("created", ""), reverse=True)
            total_items = len(user_items)
            total_pages = (total_items + per_page - 1) // per_page if per_page > 0 else 1
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            user_items = user_items[start_idx:end_idx]

        return {
            "page": page,
            "perPage": per_page,
            "totalItems": total_items,
            "totalPages": total_pages,
            "items": [
                {
                    "id": item["id"],
                    "type": item.get("type", ""),
                    "amount": item.get("amount", 0),
                    "status": item.get("status", ""),
                    "target_id": item.get("target_id", ""),
                    "created": item.get("created", ""),
                }
                for item in user_items
            ]
        }


@router.post("/cancel")
async def cancel_subscription(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Cancela a assinatura paga do usuário, voltando ao plano free."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)
        sub = await _get_subscription_admin(client, user_id)
        sub_id = sub["id"]
        current_plan = sub.get("plan_type", "free")

        if current_plan == "free":
            raise DomainError(
                code="PAYMENTS_ALREADY_FREE_PLAN",
                message="Você já está no plano gratuito.",
                status_code=400,
            )

        admin_token = await _get_admin_token(client)
        now = datetime.now(timezone.utc)
        patch = {
            "plan_type": "free",
            "credits_remaining": 3,
            "reports_remaining": 0,
            "instagram_analyses_remaining": 0,
            "video_analyses_remaining": 0,
            "expires_at": (now + timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S.000Z"),
        }

        resp = await client.patch(
            f"{POCKETBASE_URL}/api/collections/subscriptions/records/{sub_id}",
            json=patch,
            headers={"Authorization": admin_token, "Content-Type": "application/json"},
        )
        resp.raise_for_status()

        logger.info("cancel_subscription user=%s old_plan=%s", user_id, current_plan)
        return {"message": "Assinatura cancelada. Você voltou ao plano gratuito.", "plan": "free"}


@router.post("/buy-report/{analysis_id}")
async def buy_report(
    analysis_id: AnalysisIdParam,
    payload: PaymentRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)

        admin_token = await _get_admin_token(client)
        analysis_resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{analysis_id}",
            headers={"Authorization": admin_token},
        )
        if analysis_resp.status_code == 404:
            raise DomainError(
                code="ANALYSIS_NOT_FOUND",
                message="Análise não encontrada.",
                status_code=404,
            )
        analysis_resp.raise_for_status()
        owner_id = analysis_resp.json().get("user")
        if owner_id != user_id:
            raise DomainError(
                code="ANALYSIS_FORBIDDEN",
                message="Esta análise não pertence a você.",
                status_code=403,
            )

        logger.info("buy_report.start user=%s analysis=%s", user_id, analysis_id)
        return await _create_checkout_pix(
            client,
            user_id=user_id,
            purchase_type="premium_report",
            amount=49.90,
            target_id=analysis_id,
            description=f"Relatorio Premium ExplorAI - Analise {analysis_id}",
            cpf_cnpj_input=payload.cpf_cnpj,
            require_document=True,
            persist_document=False,
        )


@router.post("/buy-credits/{pack_id}")
async def buy_credits(
    pack_id: PackIdParam,
    payload: PaymentRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    pack = get_pack(pack_id)
    if not pack or pack.get("type") != "credit_pack":
        raise DomainError(
            code="PAYMENTS_INVALID_CREDIT_PACK",
            message="Pacote de créditos inválido.",
            status_code=404,
        )

    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)
        logger.info("buy_credits.start user=%s pack=%s", user_id, pack_id)
        return await _create_checkout_pix(
            client,
            user_id=user_id,
            purchase_type="credit_pack",
            amount=float(pack["price"]),
            target_id=pack_id,
            description=f"Pacote de Creditos ExplorAI - {pack['name']}",
            cpf_cnpj_input=payload.cpf_cnpj,
            require_document=True,
            persist_document=False,
        )


@router.post("/subscribe/{plan_id}")
async def subscribe_plan(
    plan_id: PlanIdParam,
    payload: PaymentRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    plan = get_plan(plan_id)
    if not plan or plan_id == "free":
        raise DomainError(
            code="PAYMENTS_INVALID_PLAN",
            message="Plano inválido para assinatura.",
            status_code=404,
        )

    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=10.0) as client:
        user_id = await authenticate_user(client, authorization)
        logger.info("subscribe.start user=%s plan=%s", user_id, plan_id)
        return await _create_checkout_subscription(
            client,
            user_id=user_id,
            purchase_type="subscription_plan",
            amount=float(plan["price_monthly"]),
            target_id=plan_id,
            description=f"Assinatura {plan['name']} ExplorAI",
            cpf_cnpj_input=payload.cpf_cnpj,
            require_document=True,
            persist_document=True,
        )


@router.post("/webhook")
async def asaas_webhook(request: Request):
    token = request.headers.get("asaas-access-token")
    if token != settings.ASAAS_WEBHOOK_TOKEN:
        raise DomainError(
            code="WEBHOOK_INVALID_TOKEN",
            message="Webhook Token inválido.",
            status_code=401,
        )

    body = await request.json()
    event = body.get("event")
    payment = body.get("payment", {})
    purchase_id = payment.get("externalReference")
    asaas_payment_id = payment.get("id")
    asaas_status = payment.get("status")

    logger.info(
        "asaas.webhook event=%s purchase=%s asaas_payment_id=%s asaas_status=%s",
        event,
        purchase_id,
        asaas_payment_id,
        asaas_status,
    )

    if _is_paid_event(event) and purchase_id:
        dedupe_key = f"webhook_{asaas_payment_id}_{event}"
        if not await _PROCESSED_OPS.claim(dedupe_key):
            logger.info("asaas.webhook duplicado. Identificador=%s_%s ignorado.", asaas_payment_id, event)
            return {"status": "ok_ignored_duplicate"}

        try:
            async with AsyncClient(timeout=15.0) as client:
                subscription_id = payment.get("subscription")
                if subscription_id:
                    async with _get_payment_lock(purchase_id):
                        purchase = await _get_purchase_admin(client, purchase_id)
                        if purchase and purchase.get("status") != "paid":
                            await _apply_purchase_effects(client, purchase)
                            await _set_purchase_status(client, purchase_id, "paid")
                else:
                    await _process_paid_purchase(client, purchase_id)
        except Exception:
            await _PROCESSED_OPS.release(dedupe_key)
            raise
        else:
            await _PROCESSED_OPS.complete(dedupe_key)

    return {"status": "ok"}


@router.post("/reconcile-pending")
async def reconcile_pending(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """Consulta compras pendentes do usuário e aplica as que já foram pagas no Asaas."""
    authorization = f"Bearer {credentials.credentials}"
    async with AsyncClient(timeout=20.0) as client:
        user_id = await authenticate_user(client, authorization)
        admin_token = await _get_admin_token(client)

        purchases_resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/purchases/records",
            params={
                "filter": f'user="{user_id}" && status="pending"',
                "sort": "-created",
                "perPage": 50,
            },
            headers={"Authorization": admin_token},
        )
        purchases_resp.raise_for_status()
        pending_items = purchases_resp.json().get("items", [])

        processed = 0
        checked = 0
        errors: list[str] = []

        for item in pending_items:
            purchase_id = item.get("id")
            asaas_payment_id = item.get("asaas_payment_id")
            if not purchase_id or not asaas_payment_id:
                continue

            checked += 1
            try:
                payment = await AsaasService.get_payment(client, asaas_payment_id)
                status = payment.get("status")
                if _is_paid_status(status):
                    applied = await _process_paid_purchase(client, purchase_id)
                    if applied:
                        processed += 1
            except Exception as e:
                logger.warning(
                    "payments.reconcile.error purchase=%s asaas_payment_id=%s err=%s",
                    purchase_id,
                    asaas_payment_id,
                    e,
                )
                errors.append(str(purchase_id))

        logger.info(
            "payments.reconcile.done user=%s pending_total=%s checked=%s processed=%s errors=%s",
            user_id,
            len(pending_items),
            checked,
            processed,
            len(errors),
        )

        return {
            "pending_total": len(pending_items),
            "checked": checked,
            "processed": processed,
            "errors": errors,
        }
