import asyncio
import httpx
import os
import sys

# Garante que consiga importar os módulos do app se executado via docker compose
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))
try:
    from app.core.config import settings
except ImportError:
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))
    from app.core.config import settings

async def init_analyses():
    POCKETBASE_URL = os.getenv("POCKETBASE_URL", "http://pocketbase:8090")
    
    async with httpx.AsyncClient() as client:
        # Pega token admin
        print(f"[*] Autenticando em {POCKETBASE_URL}...")
        try:
            resp = await client.post(f'{POCKETBASE_URL}/api/collections/_superusers/auth-with-password', 
                json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
        except:
            resp = await client.post(f'{POCKETBASE_URL}/api/admins/auth-with-password', 
                json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
            
        token = resp.json()['token']
        headers = {'Authorization': token}
        
        print("[*] Backup dos registros atuais de analyses...")
        res_list = await client.get(f'{POCKETBASE_URL}/api/collections/analyses/records?perPage=500', headers=headers)
        analyses_bkp = []
        if res_list.status_code == 200:
            analyses_bkp = res_list.json().get('items', [])
            print(f"[*] Encontrados {len(analyses_bkp)} registros para backup.")

        print("[*] Deletando collection 'analyses' velha...")
        await client.delete(f'{POCKETBASE_URL}/api/collections/analyses', headers=headers)
        
        analyses_payload = {
            "name": "analyses",
            "type": "base",
            "system": False,
            "listRule": "@request.auth.id = user",
            "viewRule": "@request.auth.id = user",
            "createRule": None, # apenas admin (backend) cria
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
                    "cascadeDelete": True, # Deleto a analise se o user for apagado
                    "maxSelect": 1,
                    "minSelect": 0
                },
                {
                    "name": "result_json",
                    "type": "json",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "maxSize": 0
                },
                {
                    "name": "fake_score",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "max": None,
                    "min": None,
                    "onlyInt": False
                },
                {
                    "name": "classification",
                    "type": "text",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "autogeneratePattern": "",
                    "max": 0,
                    "min": 0,
                    "pattern": "",
                    "primaryKey": False
                },
                {
                    "name": "ia_probability_percent",
                    "type": "number",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "max": None,
                    "min": None,
                    "onlyInt": False
                },
                {
                    "name": "ip",
                    "type": "text",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "max": 0,
                    "min": 0,
                    "primaryKey": False
                },
                {
                    "name": "image",
                    "type": "file",
                    "required": False,
                    "system": False,
                    "hidden": False,
                    "maxSelect": 1,
                    "maxSize": 10485760,
                    "mimeTypes": ["image/jpeg", "image/png", "image/webp"]
                }
            ]
        }
        res_create = await client.post(f'{POCKETBASE_URL}/api/collections', json=analyses_payload, headers=headers)
        if res_create.status_code == 200:
            print("[+] Coleção 'analyses' recriada com sucesso no formato v0.23!")
            
            # Restaurando os registros do backup (se houver e tiverem o relation user valido)
            for bkp in analyses_bkp:
                # Se era um teste sem user (como o q rodou no script), pula
                if not bkp.get('user'):
                    continue
                
                restore_data = {
                    "id": bkp.get("id"),
                    "user": bkp.get("user"),
                    "result_json": bkp.get("result_json", {}),
                    "fake_score": bkp.get("fake_score", 0),
                    "classification": bkp.get("classification", ""),
                    "ia_probability_percent": bkp.get("ia_probability_percent", 0),
                    "ip": bkp.get("ip", "")
                }
                res_restore = await client.post(f'{POCKETBASE_URL}/api/collections/analyses/records', json=restore_data, headers=headers)
                if res_restore.status_code >= 400:
                     print(f"[-] Nao foi possivel restaurar id {bkp.get('id')}: {res_restore.text}")
            print("[+] Restore finalizado.")
        else:
            print(f"[-] Erro ao recriar analyses ({res_create.status_code}):", res_create.text)
            
if __name__ == '__main__':
    asyncio.run(init_analyses())
