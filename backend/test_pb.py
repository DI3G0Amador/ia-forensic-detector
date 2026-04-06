import asyncio
import httpx

async def main():
    async with httpx.AsyncClient() as client:
        resp = await client.get('http://127.0.0.1:8090/api/collections/analyses/records?page=1&perPage=50&sort=-created')
        print("Status sem auth:", resp.status_code)
        print("Body sem auth:", resp.text)
        
        # Test auth
        try:
            r = await client.post('http://127.0.0.1:8090/api/collections/_superusers/auth-with-password', json={'identity':'diego.dlas.ia@gmail.com','password':'Teste@123456!'})
            token = r.json().get('token', '')
            print("Got admin token")
        except Exception as e:
            print("Failed to get token", e)
            return
            
        resp2 = await client.get('http://127.0.0.1:8090/api/collections/analyses/records?page=1&perPage=50&sort=-created', headers={'Authorization': token})
        print("Status admin auth (sem Bearer):", resp2.status_code)
        print("Body:", resp2.text)

        resp3 = await client.get('http://127.0.0.1:8090/api/collections/analyses/records?page=1&perPage=50&sort=-created', headers={'Authorization': f'Bearer {token}'})
        print("Status admin auth (com Bearer):", resp3.status_code)
        
if __name__ == '__main__':
    asyncio.run(main())
