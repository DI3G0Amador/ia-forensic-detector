from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from httpx import AsyncClient
import json

from ..services.pocketbase_service import POCKETBASE_URL, _get_admin_token
from ..services.pdf_service import generate_forensic_pdf

router = APIRouter(tags=["Relatórios"])
security = HTTPBearer()

@router.get("/{analysis_id}/download")
async def download_report(
    analysis_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Busca os dados de uma análise no PocketBase e gera o PDF do laudo.
    """
    authorization = f"Bearer {credentials.credentials}"
    
    async with AsyncClient(timeout=10.0) as client:
        # 1. Buscar a análise no PocketBase
        admin_token = await _get_admin_token(client)
        resp = await client.get(
            f"{POCKETBASE_URL}/api/collections/analyses/records/{analysis_id}",
            headers={"Authorization": admin_token}
        )
        
        if resp.status_code == 404:
            raise HTTPException(status_code=404, detail="Laudo não encontrado.")
        resp.raise_for_status()
        
        analysis_data = resp.json()
        user_id_owner = analysis_data.get("user")
        
        # 2. Verificar Permissão (Assinatura ou Compra Avulsa)
        from .analysis import authenticate_user
        from ..services.pocketbase_service import get_or_create_subscription
        
        authenticated_user_id = await authenticate_user(client, authorization)
        if authenticated_user_id != user_id_owner:
             raise HTTPException(status_code=403, detail="Este laudo não pertence a você.")

        # Buscar plano atual
        _, plan, _ = await get_or_create_subscription(client, authenticated_user_id, authorization)
        
        # Se não for plano ilimitado (Advanced/Pro), verificar compra avulsa
        if plan not in ["advanced", "pro"]:
            purchase_check = await client.get(
                f"{POCKETBASE_URL}/api/collections/purchases/records",
                params={"filter": f'user="{authenticated_user_id}" && target_id="{analysis_id}" && status="paid"'},
                headers={"Authorization": admin_token}
            )
            if not purchase_check.ok or not purchase_check.json().get("items"):
                raise HTTPException(
                    status_code=402, 
                    detail="Este laudo exige assinatura Advanced/Pro ou compra individual (R$ 49,90)."
                )

        result_json = json.loads(analysis_data.get("result_json", "{}"))
        
        # Inserir o ID da análise nos dados para o PDF
        result_json["analysis_id"] = analysis_id
        
        # 3. Gerar o PDF
        try:
            pdf_bytes = generate_forensic_pdf(result_json)
            
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={
                    "Content-Disposition": f"attachment; filename=laudo_forense_{analysis_id}.pdf"
                }
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Erro ao gerar PDF: {str(e)}")
