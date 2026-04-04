import asyncio, httpx, json, sys, os
sys.path.append(os.path.abspath('backend'))
from app.services.pocketbase_service import _get_admin_token

async def main():
    async with httpx.AsyncClient() as client:
        token = await _get_admin_token(client)
        payload = {
            "result_json": json.dumps({"test": 123}),
            "classification": "Provável Real",
            "user": "3nb1xi7kqxy14xb"
        }
        res = await client.post(
            'http://127.0.0.1:8090/api/collections/analyses/records',
            json=payload,
            headers={'Authorization': token}
        )
        print("Status:", res.status_code)
        print("Response:", res.text)

if __name__ == "__main__":
    asyncio.run(main())
