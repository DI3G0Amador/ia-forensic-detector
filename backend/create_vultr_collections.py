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
        sub_schema = {
            "name": "subscriptions",
            "type": "base",
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": None,
            "updateRule": None,
            "deleteRule": None,
            "schema": [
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
            print("[+] Coleção 'subscriptions' criada com rules.")
        elif res.status_code == 400 and "name" in res.text:
            print("[✓] Coleção 'subscriptions' já existia. Vamos aplicar as permissions via PATCH.")
            # Buscar a coleção e aplicar PATCH
            res_get = await client.get(f'{POCKETBASE_URL}/api/collections/subscriptions', headers=headers)
            if res_get.status_code == 200:
                sub_data = res_get.json()
                sub_data["listRule"] = "@request.auth.id = user"
                sub_data["viewRule"] = "@request.auth.id = user"
                res_patch = await client.patch(f'{POCKETBASE_URL}/api/collections/subscriptions', json=sub_data, headers=headers)
                print("[+] Permissions de 'subscriptions' atualizadas via PATCH:", res_patch.status_code)
        else:
            print("[-] Erro ao criar subscriptions:", res.text)
            
        # --- COLLECTION: purchases ---
        purchase_schema = {
            "name": "purchases",
            "type": "base",
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": "@request.auth.id != ''",
            "updateRule": None,
            "deleteRule": None,
            "schema": [
                {"name": "user", "type": "relation", "required": True, "options": {"collectionId": "_pb_users_auth_", "cascadeDelete": True, "maxSelect": 1}},
                {"name": "asaas_payment_id", "type": "text", "required": False},
                {"name": "type", "type": "select", "required": False, "options": {"values": ["credits", "plan_upgrade", "subscription_plan", "report", "avulso"]}},
                {"name": "status", "type": "select", "required": False, "options": {"values": ["pending", "received", "overdue"]}},
                {"name": "amount", "type": "number", "required": False}
            ]
        }
        res2 = await client.post(f'{POCKETBASE_URL}/api/collections', json=purchase_schema, headers=headers)
        if res2.status_code == 200:
            print("[+] Coleção 'purchases' criada com rules.")
        elif res2.status_code == 400 and "name" in res2.text:
            print("[✓] Coleção 'purchases' já existia. Vamos aplicar as permissions via PATCH.")
            # Buscar a coleção e aplicar PATCH
            res2_get = await client.get(f'{POCKETBASE_URL}/api/collections/purchases', headers=headers)
            if res2_get.status_code == 200:
                pur_data = res2_get.json()
                pur_data["listRule"] = "@request.auth.id = user"
                pur_data["viewRule"] = "@request.auth.id = user"
                # Dependendo do uso, purchases pode ser só lida pelo user
                res2_patch = await client.patch(f'{POCKETBASE_URL}/api/collections/purchases', json=pur_data, headers=headers)
                print("[+] Permissions de 'purchases' atualizadas via PATCH:", res2_patch.status_code)
        else:
            print("[-] Erro ao criar purchases:", res2.text)

if __name__ == '__main__':
    asyncio.run(init_collections())
