"""
payment_service.py — Integração com o Gateway de Pagamento ASAAS.
Documentação: https://docs.asaas.com/
"""
import logging
from typing import Optional, Dict, Any
from httpx import AsyncClient, HTTPStatusError
from ..core.config import settings

logger = logging.getLogger(__name__)

# Configurações Asaas (Sandbox por padrão se não definido)
ASAAS_URL = "https://sandbox.asaas.com/api/v3"
ASAAS_API_KEY = settings.ASAAS_API_KEY # Deve estar no .env

class AsaasService:
    @staticmethod
    async def get_headers():
        return {
            "access_token": ASAAS_API_KEY,
            "Content-Type": "application/json"
        }

    @staticmethod
    async def create_customer(client: AsyncClient, name: str, email: str, cpf_cnpj: Optional[str] = None) -> str:
        """Cria um cliente no Asaas e retorna o ID."""
        try:
            data = {
                "name": name,
                "email": email,
                "cpfCnpj": cpf_cnpj
            }
            resp = await client.post(f"{ASAAS_URL}/customers", json=data, headers=await AsaasService.get_headers())
            resp.raise_for_status()
            return resp.json()["id"]
        except Exception as e:
            logger.error(f"Erro ao criar cliente no Asaas: {e}")
            raise

    @staticmethod
    async def create_pix_payment(
        client: AsyncClient, 
        customer_id: str, 
        value: float, 
        description: str,
        external_reference: str
    ) -> Dict[str, Any]:
        """Gera uma cobrança via PIX."""
        try:
            data = {
                "customer": customer_id,
                "billingType": "PIX",
                "value": value,
                "dueDate": "2026-12-31", # Vencimento longo para teste
                "description": description,
                "externalReference": external_reference
            }
            resp = await client.post(f"{ASAAS_URL}/payments", json=data, headers=await AsaasService.get_headers())
            resp.raise_for_status()
            payment_data = resp.json()
            
            # Obter o QR Code e Copia e Cola do PIX
            payment_id = payment_data["id"]
            pix_resp = await client.get(f"{ASAAS_URL}/payments/{payment_id}/pixQrCode", headers=await AsaasService.get_headers())
            pix_data = pix_resp.json()
            
            return {
                "payment_id": payment_id,
                "payload": pix_data.get("payload"),
                "encoded_image": pix_data.get("encodedImage")
            }
        except Exception as e:
            logger.error(f"Erro ao gerar pagamento PIX no Asaas: {e}")
            raise
