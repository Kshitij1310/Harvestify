import sqlite3
def init_db():
    conn = sqlite3.connect('database.db')

    cursor = conn.cursor()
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


init_db()
