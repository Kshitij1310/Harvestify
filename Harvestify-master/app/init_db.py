import sqlite3
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS crops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_name TEXT NOT NULL,
            crop_name TEXT NOT NULL,
            price TEXT NOT NULL,
            quantity TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()
    print(" Tables 'users' and 'crops' created successfully!")
init_db()
