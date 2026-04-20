"""
payment_service.py — Integração com o Gateway de Pagamento ASAAS.
Documentação: https://docs.asaas.com/
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from httpx import AsyncClient, HTTPStatusError
from ..core.config import settings
from ..core.retry import with_retry

logger = logging.getLogger(__name__)

# Configurações Asaas
ASAAS_URL = settings.ASAAS_BASE_URL
ASAAS_API_KEY = settings.ASAAS_API_KEY.replace('$$', '$') if settings.ASAAS_API_KEY else ""


class AsaasService:
    @staticmethod
    async def get_headers():
        if not ASAAS_API_KEY:
            raise RuntimeError("ASAAS_API_KEY não configurada")
        return {"access_token": ASAAS_API_KEY, "Content-Type": "application/json"}

    @staticmethod
    @with_retry()
    async def create_customer(
        client: AsyncClient,
        name: str,
        email: str,
        cpf_cnpj: Optional[str] = None,
        external_reference: Optional[str] = None,
    ) -> str:
        """Cria um cliente no Asaas e retorna o ID."""
        try:
            data = {"name": name, "email": email}
            if cpf_cnpj:
                data["cpfCnpj"] = cpf_cnpj
            if external_reference:
                data["externalReference"] = external_reference
            resp = await client.post(
                f"{ASAAS_URL}/customers",
                json=data,
                headers=await AsaasService.get_headers(),
            )
            resp.raise_for_status()
            return resp.json()["id"]
        except Exception as e:
            logger.error("Erro ao criar cliente no Asaas: %s", e)
            raise

    @staticmethod
    @with_retry()
    async def find_customer_by_external_reference(
        client: AsyncClient, external_reference: str
    ) -> Optional[str]:
        try:
            resp = await client.get(
                f"{ASAAS_URL}/customers",
                params={"externalReference": external_reference},
                headers=await AsaasService.get_headers(),
            )
            resp.raise_for_status()
            items = resp.json().get("data", [])
            if items:
                return items[0].get("id")
            return None
        except Exception:
            return None

    @staticmethod
    @with_retry()
    async def find_customer_by_email(client: AsyncClient, email: str) -> Optional[str]:
        try:
            resp = await client.get(
                f"{ASAAS_URL}/customers",
                params={"email": email},
                headers=await AsaasService.get_headers(),
            )
            resp.raise_for_status()
            items = resp.json().get("data", [])
            if items:
                return items[0].get("id")
            return None
        except Exception:
            return None

    @staticmethod
    @with_retry(max_attempts=2)
    async def update_customer_document(
        client: AsyncClient, customer_id: str, cpf_cnpj: str
    ) -> None:
        """Atualiza documento do cliente existente no Asaas."""
        payload = {"cpfCnpj": cpf_cnpj}
        last_error: Exception | None = None

        for method in ("PUT", "POST"):
            try:
                resp = await client.request(
                    method,
                    f"{ASAAS_URL}/customers/{customer_id}",
                    json=payload,
                    headers=await AsaasService.get_headers(),
                )
                resp.raise_for_status()
                return
            except Exception as e:
                last_error = e

        if last_error:
            raise last_error

    @staticmethod
    async def ensure_customer(
        client: AsyncClient,
        user_id: str,
        name: str,
        email: str,
        cpf_cnpj: Optional[str] = None,
    ) -> str:
        customer_id = await AsaasService.find_customer_by_external_reference(
            client, user_id
        )
        if customer_id:
            if cpf_cnpj:
                try:
                    await AsaasService.update_customer_document(
                        client, customer_id, cpf_cnpj
                    )
                except Exception:
                    pass
            return customer_id

        customer_id = await AsaasService.find_customer_by_email(client, email)
        if customer_id:
            if cpf_cnpj:
                try:
                    await AsaasService.update_customer_document(
                        client, customer_id, cpf_cnpj
                    )
                except Exception:
                    pass
            return customer_id

        return await AsaasService.create_customer(
            client,
            name=name,
            email=email,
            cpf_cnpj=cpf_cnpj,
            external_reference=user_id,
        )

    @staticmethod
    @with_retry()
    async def create_pix_payment(
        client: AsyncClient,
        customer_id: str,
        value: float,
        description: str,
        external_reference: str,
    ) -> Dict[str, Any]:
        """Gera uma cobrança via PIX."""
        try:
            due_date = (datetime.utcnow() + timedelta(days=3)).strftime("%Y-%m-%d")
            data = {
                "customer": customer_id,
                "billingType": "PIX",
                "value": value,
                "dueDate": due_date,
                "description": description,
                "externalReference": external_reference,
            }
            resp = await client.post(
                f"{ASAAS_URL}/payments",
                json=data,
                headers=await AsaasService.get_headers(),
            )
            resp.raise_for_status()
            payment_data = resp.json()

            # Obter o QR Code e Copia e Cola do PIX
            payment_id = payment_data["id"]
            pix_resp = await client.get(
                f"{ASAAS_URL}/payments/{payment_id}/pixQrCode",
                headers=await AsaasService.get_headers(),
            )
            pix_data = pix_resp.json()

            return {
                "payment_id": payment_id,
                "payload": pix_data.get("payload"),
                "encoded_image": pix_data.get("encodedImage"),
            }
        except HTTPStatusError as e:
            body = ""
            try:
                body = e.response.text
            except Exception:
                body = "<sem body>"
            logger.error(
                "Erro Asaas ao gerar PIX: status=%s customer=%s external_reference=%s body=%s",
                e.response.status_code,
                customer_id,
                external_reference,
                body,
            )
            raise
        except Exception as e:
            logger.error(
                "Erro inesperado ao gerar pagamento PIX no Asaas: customer=%s external_reference=%s err=%s",
                customer_id,
                external_reference,
                e,
            )
            raise

    @staticmethod
    @with_retry()
    async def create_subscription(
        client: AsyncClient,
        customer_id: str,
        value: float,
        description: str,
        external_reference: str,
        cycle: str = "MONTHLY",
        billing_type: str = "PIX"
    ) -> Dict[str, Any]:
        """Gera uma assinatura recorrente no Asaas."""
        try:
            # A cobrança inicial é hoje (para liberar uso na hora)
            next_due_date = datetime.utcnow().strftime("%Y-%m-%d")
            data = {
                "customer": customer_id,
                "billingType": billing_type,
                "value": value,
                "nextDueDate": next_due_date,
                "cycle": cycle,
                "description": description,
                "externalReference": external_reference,
            }
            resp = await client.post(
                f"{ASAAS_URL}/subscriptions",
                json=data,
                headers=await AsaasService.get_headers(),
            )
            resp.raise_for_status()
            sub_data = resp.json()
            sub_id = sub_data["id"]

            # Com billingType PIX/Boleto, a API do Asaas gera a respectiva cobrança (payment) filha
            # Vamos consultar os pagamentos da assinatura para retornar o QR Code da primeira fatura
            params = {"subscription": sub_id, "limit": 1}
            payments_resp = await client.get(
                f"{ASAAS_URL}/payments",
                params=params,
                headers=await AsaasService.get_headers(),
            )
            payments_resp.raise_for_status()
            payments_data = payments_resp.json()
            
            payment_id = None
            pix_payload = None
            pix_encoded_image = None
            
            if payments_data.get("data") and len(payments_data["data"]) > 0:
                first_payment = payments_data["data"][0]
                payment_id = first_payment["id"]
                
                # Se for PIX, puxar qr code
                if billing_type == "PIX":
                    pix_resp = await client.get(
                        f"{ASAAS_URL}/payments/{payment_id}/pixQrCode",
                        headers=await AsaasService.get_headers(),
                    )
                    if pix_resp.status_code == 200:
                        pix_qr = pix_resp.json()
                        pix_payload = pix_qr.get("payload")
                        pix_encoded_image = pix_qr.get("encodedImage")
            
            return {
                "subscription_id": sub_id,
                "payment_id": payment_id,
                "payload": pix_payload,
                "encoded_image": pix_encoded_image,
                "status": sub_data.get("status")
            }
        except HTTPStatusError as e:
            body = e.response.text
            logger.error(
                "Erro Asaas ao gerar assinatura: status=%s customer=%s external_reference=%s body=%s",
                e.response.status_code,
                customer_id,
                external_reference,
                body,
            )
            raise
        except Exception as e:
            logger.error(
                "Erro inesperado ao gerar assinatura no Asaas: customer=%s external_reference=%s err=%s",
                customer_id,
                external_reference,
                e,
            )
            raise

    @staticmethod
    @with_retry(max_attempts=4)
    async def get_payment(client: AsyncClient, payment_id: str) -> Dict[str, Any]:
        """Busca status de um pagamento no Asaas."""
        resp = await client.get(
            f"{ASAAS_URL}/payments/{payment_id}",
            headers=await AsaasService.get_headers(),
        )
        resp.raise_for_status()
        return resp.json()
