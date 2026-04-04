import requests
import os
from dotenv import load_dotenv

# Tenta carregar do .env caso esteja rodando localmente
load_dotenv()

PB_URL = os.getenv("POCKETBASE_URL", "http://127.0.0.1:8090")
ADMIN_EMAIL = os.getenv("POCKETBASE_ADMIN_EMAIL")
ADMIN_PASS = os.getenv("POCKETBASE_ADMIN_PASSWORD")

if not ADMIN_EMAIL or not ADMIN_PASS:
    raise ValueError(
        "⚠️  POCKETBASE_ADMIN_EMAIL e POCKETBASE_ADMIN_PASSWORD precisam estar no seu .env!"
    )


def setup():
    print("1. Autenticando...")
    auth_resp = requests.post(
        f"{PB_URL}/api/collections/_superusers/auth-with-password",
        json={"identity": ADMIN_EMAIL, "password": ADMIN_PASS},
    )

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
                "maxSelect": 1,
            },
            {"name": "credits_remaining", "type": "number", "min": 0},
            {"name": "last_reset", "type": "date"},
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user",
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
                "maxSelect": 1,
            },
            {"name": "result_json", "type": "json"},
            {"name": "fake_score", "type": "number"},
            {"name": "classification", "type": "text"},
            {"name": "ia_probability_percent", "type": "number"},
            {"name": "ip", "type": "text"},
            {
                "name": "image",
                "type": "file",
                "maxSelect": 1,
                "maxSize": 10485760,
                "mimeTypes": ["image/jpeg", "image/png", "image/webp"],
            },
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user",
    }

    # --- COLLECTION SUBSCRIPTIONS ---
    print("5. Criando 'subscriptions'...")
    subscriptions_data = {
        "name": "subscriptions",
        "type": "base",
        "fields": [
            {
                "name": "user",
                "type": "relation",
                "required": True,
                "onDelete": "cascade",
                "collectionId": users_id,
                "maxSelect": 1,
            },
            {
                "name": "plan_type",
                "type": "select",
                "required": True,
                "values": ["free", "basic", "advanced", "pro"],
            },
            {"name": "expires_at", "type": "date"},
            {"name": "credits_remaining", "type": "number", "min": 0},
            {"name": "reports_remaining", "type": "number", "min": 0},
            {"name": "instagram_analyses_remaining", "type": "number", "min": 0},
            {"name": "video_analyses_remaining", "type": "number", "min": 0},
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user",
    }

    # --- COLLECTION PURCHASES ---
    print("6. Criando 'purchases'...")
    purchases_data = {
        "name": "purchases",
        "type": "base",
        "fields": [
            {
                "name": "user",
                "type": "relation",
                "required": True,
                "onDelete": "cascade",
                "collectionId": users_id,
                "maxSelect": 1,
            },
            {
                "name": "type",
                "type": "select",
                "required": True,
                "values": ["credit_pack", "premium_report", "subscription_plan"],
            },
            {"name": "amount", "type": "number", "min": 0},
            {
                "name": "status",
                "type": "select",
                "required": True,
                "values": ["pending", "paid", "failed"],
            },
            {"name": "asaas_payment_id", "type": "text"},
            {"name": "target_id", "type": "text"},
        ],
        "listRule": "@request.auth.id = user",
        "viewRule": "@request.auth.id = user",
    }

    for coll in [credits_data, analyses_data, subscriptions_data, purchases_data]:
        res = requests.post(f"{PB_URL}/api/collections", headers=headers, json=coll)
        if res.ok:
            print(f" ✅ Collection '{coll['name']}' criada!")
        else:
            print(f" ⚠️ Erro na '{coll['name']}': {res.text}")


if __name__ == "__main__":
    setup()
