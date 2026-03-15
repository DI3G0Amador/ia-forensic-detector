import sqlite3
import json

db_path = "C:/Projetos/pocketbase/pb_data/data.db"

def inspect_and_secure():
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Check collections
    cursor.execute("SELECT id, name, listRule, viewRule, createRule, updateRule, deleteRule FROM _collections WHERE name IN ('users', 'credits', 'analyses')")
    collections = cursor.fetchall()
    
    for c in collections:
        print(f"Collection: {c['name']}")
        print(f"  List: {c['listRule']}")
        print(f"  View: {c['viewRule']}")
        print(f"  Create: {c['createRule']}")
        print(f"  Update: {c['updateRule']}")
        print(f"  Delete: {c['deleteRule']}")
        print("-" * 30)

    # SECURE users
    # list/view: id = @request.auth.id
    # update/delete: id = @request.auth.id
    cursor.execute("""
        UPDATE _collections 
        SET listRule = 'id = @request.auth.id',
            viewRule = 'id = @request.auth.id',
            updateRule = 'id = @request.auth.id',
            deleteRule = 'id = @request.auth.id'
        WHERE name = 'users'
    """)

    # SECURE credits
    # list/view: user = @request.auth.id
    # create/update/delete: None (Admin only)
    cursor.execute("""
        UPDATE _collections 
        SET listRule = 'user = @request.auth.id',
            viewRule = 'user = @request.auth.id',
            createRule = NULL,
            updateRule = NULL,
            deleteRule = NULL
        WHERE name = 'credits'
    """)

    # SECURE analyses
    # list/view: user = @request.auth.id
    # create/update/delete: None (Admin only)  <- Actually backend creates it, so Admin only is perfect.
    cursor.execute("""
        UPDATE _collections 
        SET listRule = 'user = @request.auth.id',
            viewRule = 'user = @request.auth.id',
            createRule = NULL,
            updateRule = NULL,
            deleteRule = NULL
        WHERE name = 'analyses'
    """)
    
    conn.commit()
    print("Locked down all rules.")
    conn.close()

if __name__ == "__main__":
    inspect_and_secure()
