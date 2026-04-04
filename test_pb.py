import asyncio, httpx, json, os, sys; sys.path.append(os.path.abspath('backend')); from app.services.pocketbase_service import _get_admin_token; async def main():
  async with httpx.AsyncClient() as client:
    token = await _get_admin_token(client);
    res = await client.post('http://127.0.0.1:8090/api/collections/analyses/records', json={'result_json': {}, 'classification': 'Provável Real', 'user': '3nb1xi7kqxy14xb', 'fake_score': 0.1, 'ia_probability_percent': 10.0, 'ip': '127.0.0.1'}, headers={'Authorization': token});
    print(res.status_code, res.text);
asyncio.run(main());
