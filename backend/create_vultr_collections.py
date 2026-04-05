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
        # Deleta a coleção corrompida (se existir)
        del_res = await client.delete(f'{POCKETBASE_URL}/api/collections/subscriptions', headers=headers)
        print(f"[*] Delete subscriptions: {del_res.status_code}")
        
        # Formato v0.23: propriedades no nível raiz do field, sem 'options'
        sub_payload = {
            "name": "subscriptions",
            "type": "base",
            "system": False,
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": None,
            "updateRule": None,
            "deleteRule": None,
            "fields": [
                {
                    "name": "user",
                    "type": "relation",
                    "required": True,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "collectionId": "_pb_users_auth_",
                    "cascadeDelete": True,
                    "maxSelect": 1,
                    "minSelect": 0
                },
                {
                    "name": "plan_type",
                    "type": "text",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "autogeneratePattern": "",
                    "max": 0,
                    "min": 0,
                    "pattern": "",
                    "primaryKey": False
                },
                {
                    "name": "credits_remaining",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": None,
                    "min": 0,
                    "onlyInt": False
                },
                {
                    "name": "reports_remaining",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": None,
                    "min": 0,
                    "onlyInt": False
                },
                {
                    "name": "instagram_analyses_remaining",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": None,
                    "min": 0,
                    "onlyInt": False
                },
                {
                    "name": "video_analyses_remaining",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": None,
                    "min": 0,
                    "onlyInt": False
                },
                {
                    "name": "expires_at",
                    "type": "date",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": "",
                    "min": ""
                }
            ]
        }
        res = await client.post(f'{POCKETBASE_URL}/api/collections', json=sub_payload, headers=headers)
        if res.status_code == 200:
            print("[+] Coleção 'subscriptions' criada com sucesso!")
        else:
            print(f"[-] Erro ao criar subscriptions ({res.status_code}):", res.text)
            
        # --- COLLECTION: purchases ---
        # Deleta a coleção corrompida (se existir)
        del_res2 = await client.delete(f'{POCKETBASE_URL}/api/collections/purchases', headers=headers)
        print(f"[*] Delete purchases: {del_res2.status_code}")
        
        purchase_payload = {
            "name": "purchases",
            "type": "base",
            "system": False,
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": "@request.auth.id != ''",
            "updateRule": None,
            "deleteRule": None,
            "fields": [
                {
                    "name": "user",
                    "type": "relation",
                    "required": True,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "collectionId": "_pb_users_auth_",
                    "cascadeDelete": True,
                    "maxSelect": 1,
                    "minSelect": 0
                },
                {
                    "name": "asaas_payment_id",
                    "type": "text",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "autogeneratePattern": "",
                    "max": 0,
                    "min": 0,
                    "pattern": "",
                    "primaryKey": False
                },
                {
                    "name": "type",
                    "type": "select",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "maxSelect": 1,
                    "values": ["credits", "plan_upgrade", "subscription_plan", "report", "avulso"]
                },
                {
                    "name": "status",
                    "type": "select",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "maxSelect": 1,
                    "values": ["pending", "received", "overdue"]
                },
                {
                    "name": "amount",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "presentable": False,
                    "max": None,
                    "min": 0,
                    "onlyInt": False
                }
            ]
        }
        res2 = await client.post(f'{POCKETBASE_URL}/api/collections', json=purchase_payload, headers=headers)
        if res2.status_code == 200:
            print("[+] Coleção 'purchases' criada com sucesso!")
        else:
            print(f"[-] Erro ao criar purchases ({res2.status_code}):", res2.text)

if __name__ == '__main__':
    asyncio.run(init_collections())
