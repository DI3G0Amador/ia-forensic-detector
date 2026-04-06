import asyncio
import httpx

async def main():
    async with httpx.AsyncClient() as c:
        # Test 1: Simple GET without sort
        r1 = await c.get('http://pocketbase:8090/api/collections/analyses/records')
        print('Test 1 (No sort):', r1.status_code, r1.text[:200])

        # Test 2: GET with sort=-created
        r2 = await c.get('http://pocketbase:8090/api/collections/analyses/records?sort=-created')
        print('Test 2 (sort=-created):', r2.status_code, r2.text[:200])

        # Test 3: Authenticate and get token
        r_auth = await c.post('http://pocketbase:8090/api/collections/_superusers/auth-with-password', json={'identity':'diego.dlas.ia@gmail.com','password':'Teste@123456!'})
        if r_auth.status_code == 200:
            token = r_auth.json()['token']
            
            # Test 4: GET with sort=-created AND admin token without 'Bearer '
            r3 = await c.get('http://pocketbase:8090/api/collections/analyses/records?sort=-created', headers={'Authorization': token})
            print('Test 3 (Admin Token without Bearer):', r3.status_code, r3.text[:200])
        else:
            print("Admin auth failed", r_auth.status_code)

if __name__ == '__main__':
    asyncio.run(main())
