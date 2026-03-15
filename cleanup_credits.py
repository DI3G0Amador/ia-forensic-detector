import sqlite3

db_path = "C:/Projetos/pocketbase/pb_data/data.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Clean up attacker's duplicate credits
cursor.execute("DELETE FROM credits WHERE user = 'zmllttkmxkunwi3'")
conn.commit()
print("Cleaned up attacker credits.")
conn.close()
