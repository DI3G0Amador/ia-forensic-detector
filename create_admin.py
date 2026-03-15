import sqlite3
import bcrypt
import os

# Emulate PocketBase's bcrypt hashing
password = b"admin12345"
salt = bcrypt.gensalt(rounds=12)
hashed = bcrypt.hashpw(password, salt)

# Connect to PocketBase db
db_path = "C:/Projetos/pocketbase/pb_data/data.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check if admin already exists
cursor.execute("SELECT id FROM _admins WHERE email = 'admin@explorai.com'")
admin = cursor.fetchone()

if not admin:
    # Insert new admin
    import string, random
    import datetime
    
    # Generate random 15 char id matching PocketBase format
    chars = string.ascii_lowercase + string.digits
    new_id = ''.join(random.choice(chars) for _ in range(15))
    
    now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.000Z')
    
    cursor.execute("""
        INSERT INTO _admins (id, email, passwordHash, created, updated)
        VALUES (?, ?, ?, ?, ?)
    """, (new_id, 'admin@explorai.com', hashed.decode('utf-8'), now, now))
    
    conn.commit()
    print("Admin inserted successfully.")
else:
    print("Admin already exists.")

conn.close()
