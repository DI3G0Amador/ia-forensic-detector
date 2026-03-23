from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from httpx import AsyncClient
import logging

from ..services.payment_service import AsaasService
from ..services.pocketbase_service import (
    authenticate_user, 
    POCKETBASE_URL, 
    _get_admin_token
)
from ..core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Pagamentos"])
security = HTTPBearer()

@router.post("/buy-report/{analysis_id}")
async def buy_report(
    analysis_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Gera uma cobrança PIX para um laudo individual."""
    authorization = f"Bearer {credentials.credentials}"
    
    async with AsyncClient(timeout=10.0) as client:
        # 1. Autenticar usuário
        user_id = await authenticate_user(client, authorization)
        
        # 2. Criar registro de compra pendente no PocketBase
        admin_token = await _get_admin_token(client)
        purchase_data = {
            "user": user_id,
            "type": "premium_report",
            "amount": 49.90,
            "status": "pending",
            "target_id": analysis_id
        }
        
        pb_resp = await client.post(
            f"{POCKETBASE_URL}/api/collections/purchases/records",
            json=purchase_data,
            headers={"Authorization": admin_token}
        )
        pb_resp.raise_for_status()
        purchase_record = pb_resp.json()
        purchase_id = purchase_record["id"]
        
        # 3. Gerar PIX no Asaas
        # (Para produção, precisaríamos do CPF/CNPJ do usuário salvo no perfil)
        # Usaremos um Customer ID de teste ou criaremos um genérico
        # Por enquanto, assumimos que o customer já existe ou usamos dados do user
        customer_id = "cus_000005952615" # ID de Exemplo Sandbox
        
        pix_data = await AsaasService.create_pix_payment(
            client,
            customer_id=customer_id,
            value=49.90,
            description=f"Laudo Forense ExplorAI - ID {analysis_id}",
            external_reference=purchase_id
        )
        
        # 4. Atualizar compra com o ID do Asaas
        await client.patch(
            f"{POCKETBASE_URL}/api/collections/purchases/records/{purchase_id}",
            json={"asaas_payment_id": pix_data["payment_id"]},
            headers={"Authorization": admin_token}
        )
        
        return {
            "purchase_id": purchase_id,
            "pix_payload": pix_data["payload"],
            "pix_qr_code": pix_data["encoded_image"]
        }

@router.post("/webhook")
async def asaas_webhook(request: Request):
    """Recebe notificações de pagamento do Asaas."""
    # Verificar Token de Segurança
    token = request.headers.get("asaas-access-token")
    if token != settings.ASAAS_WEBHOOK_TOKEN:
        raise HTTPException(status_code=401, detail="Webhook Token Inválido")
    
    body = await request.json()
    event = body.get("event")
    payment = body.get("payment", {})
    purchase_id = payment.get("externalReference")
    
    logger.info(f"Webhook Asaas Recebido: {event} para Compra {purchase_id}")
    
    if event in ["PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"]:
        async with AsyncClient(timeout=10.0) as client:
            admin_token = await _get_admin_token(client)
            
            # 1. Marcar compra como paga
            await client.patch(
                f"{POCKETBASE_URL}/api/collections/purchases/records/{purchase_id}",
                json={"status": "paid"},
                headers={"Authorization": admin_token}
            )
            
            # 2. Se for assinatura, atualizar plano (Lógica futura)
            # 3. Logar sucesso
            logger.info(f"Pagamento Aprovado: Compra {purchase_id} processada com sucesso.")
            
    return {"status": "ok"}
