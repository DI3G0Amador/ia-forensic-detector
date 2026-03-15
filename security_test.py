import requests
import json

PB_URL = "http://127.0.0.1:8090"

def test_security():
    # 1. Register a test attacker
    attacker_email = "hacker@test.com"
    attacker_password = "password123456"
    
    print("[-] Creating attacker account...")
    res = requests.post(f"{PB_URL}/api/collections/users/records", json={
        "email": attacker_email,
        "password": attacker_password,
        "passwordConfirm": attacker_password,
        "name": "Hacker"
    })
    
    if res.status_code not in [200, 201, 400]:
        print(f"Failed to create attacker: {res.text}")
        return
        
    # 2. Login to get token
    print("[-] Logging in as attacker...")
    res = requests.post(f"{PB_URL}/api/collections/users/auth-with-password", json={
        "identity": attacker_email,
        "password": attacker_password
    })
    
    if res.status_code != 200:
        print("Failed to login")
        return
        
    auth_data = res.json()
    token = auth_data["token"]
    user_id = auth_data["record"]["id"]
    headers = {"Authorization": token}
    
    print(f"[+] Authenticated successfully as {user_id}")
    
    # 3. Test: Can I read ALL users? (Data leak)
    print("\n[TEST 1] LEAK: Can I list all users?")
    res = requests.get(f"{PB_URL}/api/collections/users/records", headers=headers)
    if res.status_code == 200:
        users = res.json().get("items", [])
        print(f"  [VULNERABLE] Successfully listed {len(users)} users! First user: {users[0].get('email')}")
    else:
        print(f"  [SECURE] Failed to list users: {res.status_code}")

    # 4. Trigger credit creation by hitting backend (to ensure we have a credit record)
    # Actually pocketbase_service creates it. Let's create it directly via PB first.
    print("\n[TEST 2] BYPASS: Can I create my own credit record with 9999 credits?")
    res = requests.post(f"{PB_URL}/api/collections/credits/records", headers=headers, json={
        "user": user_id,
        "credits_left": 9999
    })
    if res.status_code == 200:
        credit_id = res.json()["id"]
        print(f"  [VULNERABLE] Created credit record with 9999 credits! ID: {credit_id}")
    else:
        print(f"  [INFO] Creation failed ({res.status_code}). Will try to use backend to create one.")
        # Hit backend /credits endpoint
        backend_headers = {"Authorization": f"Bearer {token}"}
        res_back = requests.get("http://127.0.0.1:8000/analysis/credits", headers=backend_headers)
        if res_back.status_code != 200:
            print(f"  Failed backend get: {res_back.text}")
            return
            
    # Need to get the credit ID 
    res = requests.get(f"{PB_URL}/api/collections/credits/records", params={"filter": f'user="{user_id}"'}, headers=headers)
    if res.status_code == 200 and len(res.json()["items"]) > 0:
        credit_id = res.json()["items"][0]["id"]
        credits_left = res.json()["items"][0]["credits_left"]
        print(f"  Current credits: {credits_left} (ID: {credit_id})")
        
        # 5. Test: Can I update my own credits?
        print("\n[TEST 3] BYPASS: Can I update my own credits to 9999?")
        res = requests.patch(f"{PB_URL}/api/collections/credits/records/{credit_id}", headers=headers, json={
            "credits_left": 9999
        })
        if res.status_code == 200:
            print(f"  [VULNERABLE] Successfully updated credits to {res.json()['credits_left']}!!")
        else:
            print(f"  [SECURE] Failed to update my credits: {res.status_code}")
    else:
        print("  Could not fetch my credit record to test update bypass.")

    # 6. Test: Can I read ALL analyses?
    print("\n[TEST 4] LEAK: Can I list all analyses from other users?")
    res = requests.get(f"{PB_URL}/api/collections/analyses/records", headers=headers)
    if res.status_code == 200:
        analyses = res.json().get("items", [])
        if len(analyses) > 0:
            print(f"  [VULNERABLE] Successfully listed {len(analyses)} analysis records! Including others' data.")
        else:
            print(f"  [INFO] Listed successfully, but 0 records found. Might be vulnerable.")
    else:
        print(f"  [SECURE] Failed to list analyses: {res.status_code}")

if __name__ == "__main__":
    test_security()
