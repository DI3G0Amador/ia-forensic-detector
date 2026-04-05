import asyncio
import httpx
import os
import sys

# Garante que consiga importar os módulos do app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))
try:
    from app.core.config import settings
except ImportError:
    # Fallback se executado no dir raiz
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))
    from app.core.config import settings

async def init_collections():
    POCKETBASE_URL = os.getenv("POCKETBASE_URL", "http://pocketbase:8090")
    
    async with httpx.AsyncClient() as client:
        # Pega token admin (v0.22/v0.23)
        print(f"[*] Autenticando em {POCKETBASE_URL}...")
        try:
            resp = await client.post(f'{POCKETBASE_URL}/api/collections/_superusers/auth-with-password', 
                json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
        except:
            # Fallback (v0.21)
            resp = await client.post(f'{POCKETBASE_URL}/api/admins/auth-with-password', 
                json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
            
        token = resp.json()['token']
        headers = {'Authorization': token}
        print("[+] Autenticado com sucesso.")

        # --- COLLECTION: subscriptions ---
        # 1. Deleta a coleção corrompida (se existir)
        await client.delete(f'{POCKETBASE_URL}/api/collections/subscriptions', headers=headers)
        
        sub_schema = {
            "name": "subscriptions",
            "type": "base",
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": None,
            "updateRule": None,
            "deleteRule": None,
            "fields": [
                {"name": "user", "type": "relation", "required": True, "options": {"collectionId": "_pb_users_auth_", "cascadeDelete": True, "maxSelect": 1}},
                {"name": "plan_type", "type": "text", "required": False},
                {"name": "credits_remaining", "type": "number", "required": False},
                {"name": "reports_remaining", "type": "number", "required": False},
                {"name": "instagram_analyses_remaining", "type": "number", "required": False},
                {"name": "video_analyses_remaining", "type": "number", "required": False},
                {"name": "expires_at", "type": "date", "required": False}
            ]
        }
        res = await client.post(f'{POCKETBASE_URL}/api/collections', json=sub_schema, headers=headers)
        if res.status_code == 200:
            print("[+] Coleção 'subscriptions' RE-criada do zero com rules e fields.")
        else:
            print("[-] Erro ao recriar subscriptions:", res.text)
            
        # --- COLLECTION: purchases ---
        # 1. Deleta a coleção corrompida (se existir)
        await client.delete(f'{POCKETBASE_URL}/api/collections/purchases', headers=headers)
        
        purchase_schema = {
            "name": "purchases",
            "type": "base",
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": "@request.auth.id != ''",
            "updateRule": None,
            "deleteRule": None,
            "fields": [
                {"name": "user", "type": "relation", "required": True, "options": {"collectionId": "_pb_users_auth_", "cascadeDelete": True, "maxSelect": 1}},
                {"name": "asaas_payment_id", "type": "text", "required": False},
                {"name": "type", "type": "select", "required": False, "options": {"values": ["credits", "plan_upgrade", "subscription_plan", "report", "avulso"]}},
                {"name": "status", "type": "select", "required": False, "options": {"values": ["pending", "received", "overdue"]}},
                {"name": "amount", "type": "number", "required": False}
            ]
        }
        res2 = await client.post(f'{POCKETBASE_URL}/api/collections', json=purchase_schema, headers=headers)
        if res2.status_code == 200:
            print("[+] Coleção 'purchases' RE-criada do zero com rules e fields.")
        else:
            print("[-] Erro ao recriar purchases:", res2.text)

if __name__ == '__main__':
    asyncio.run(init_collections())
