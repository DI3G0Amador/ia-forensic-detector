import requests

PB_URL = "http://pocketbase:8090"
ADMIN_EMAIL = "diego.dlas.ia@gmail.com" 
ADMIN_PASS = "Teste@123456!" 

def setup():
    print("1. Autenticando...")
    auth_resp = requests.post(f"{PB_URL}/api/collections/_superusers/auth-with-password", json={
        "identity": ADMIN_EMAIL, "password": ADMIN_PASS
    })
    
    if not auth_resp.ok:
        print(f"❌ Erro no login: {auth_resp.text}")
        return

    token = auth_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("2. Buscando ID de 'users'...")
    users_resp = requests.get(f"{PB_URL}/api/collections/users", headers=headers).json()
    users_id = users_resp["id"]

    # --- COLLECTION CREDITS ---
    print("3. Criando 'credits'...")
    credits_data = {
        "name": "credits",
        "type": "base",
        "fields": [
            {
                "name": "user",
                "type": "relation",
                "required": True,
                "onDelete": "cascade",
                "collectionId": users_id,
                "maxSelect": 1
            },
            { "name": "credits_remaining", "type": "number", "min": 0 },
            { "name": "last_reset", "type": "date" }
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user"
    }
    
    # --- COLLECTION ANALYSES ---
    print("4. Criando 'analyses'...")
    analyses_data = {
        "name": "analyses",
        "type": "base",
        "fields": [
            {
                "name": "user",
                "type": "relation",
                "onDelete": "cascade",
                "collectionId": users_id,
                "maxSelect": 1
            },
            { "name": "result_json", "type": "json" },
            { "name": "fake_score", "type": "number" },
            { "name": "classification", "type": "text" },
            { "name": "ia_probability_percent", "type": "number" },
            { "name": "ip", "type": "text" },
            {
                "name": "image",
                "type": "file",
                "maxSelect": 1,
                "maxSize": 10485760,
                "mimeTypes": ["image/jpeg", "image/png", "image/webp"]
            }
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user"
    }

    for coll in [credits_data, analyses_data]:
        res = requests.post(f"{PB_URL}/api/collections", headers=headers, json=coll)
        if res.ok:
            print(f" ✅ Collection '{coll['name']}' criada!")
        else:
            print(f" ⚠️ Erro na '{coll['name']}': {res.text}")

if __name__ == "__main__":
    setup()