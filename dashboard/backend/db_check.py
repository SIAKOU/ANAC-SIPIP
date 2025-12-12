import sqlite3

# Connect to the database
conn = sqlite3.connect('S:/ANAC/storage/database/dashboard.db')
cursor = conn.cursor()

# Check chat history table structure
cursor.execute("PRAGMA table_info(chat_history)")
columns = cursor.fetchall()
print("\nChat history table structure:")
for col in columns:
    print(f"  - {col[1]} ({col[2]}) {'PRIMARY KEY' if col[5] else ''} {'NOT NULL' if col[3] else ''}")

# Try to insert a record
try:
    cursor.execute("""
        INSERT INTO chat_history (user_id, message, response, intent, entities)
        VALUES (?, ?, ?, ?, ?)
    """, (1, "Test message", "Test response", "test_intent", "[]"))
    conn.commit()
    print("Record inserted successfully")
except Exception as e:
    print(f"Error inserting record: {e}")

# Check if the record was inserted
cursor.execute("SELECT COUNT(*) FROM chat_history")
count = cursor.fetchone()[0]
print(f"Number of records in chat_history: {count}")

# Close connection
conn.close()