import asyncio, httpx
import os, sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.config import settings

async def fix():
    async with httpx.AsyncClient() as client:
        # Pega token admin (Testando v0.22)
        try:
            resp = await client.post('http://127.0.0.1:8090/api/collections/_superusers/auth-with-password', json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
        except:
            # Fallback (v0.21)
            resp = await client.post('http://127.0.0.1:8090/api/admins/auth-with-password', json={'identity': settings.POCKETBASE_ADMIN_EMAIL, 'password': settings.POCKETBASE_ADMIN_PASSWORD})
            resp.raise_for_status()
            
        token = resp.json()['token']
        # Fetch collection
        coll = await client.get('http://127.0.0.1:8090/api/collections/purchases', headers={'Authorization': token})
        coll.raise_for_status()
        data = coll.json()
        
        # Patch schema
        for f in data['fields']:
            if f['name'] == 'type':
                if 'subscription_plan' not in f['values']:
                    f['values'].append('subscription_plan')
                
        res = await client.patch('http://127.0.0.1:8090/api/collections/purchases', json=data, headers={'Authorization': token})
        print(f"PATCH Status: {res.status_code}")
        if res.status_code >= 400:
            print(res.text)

if __name__ == '__main__':
    asyncio.run(fix())
