# database/db.py
import mysql.connector
from mysql.connector import Error

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host='localhost',
            user='root',
            password='',
            database='neurosecure_db'
        )
        return connection
    except Error as e:
        print(f"Erreur de connexion à la DB: {e}")
        return None

def log_system_action(user_id, action, ip_address, details=None):
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO SystemLogs (user_id, action, ip_address, details) 
                VALUES (%s, %s, %s, %s)
            """, (user_id, action, ip_address, details))
            conn.commit()
            cursor.close()
            conn.close()
        except Error as e:
            print(f"Erreur log: {e}")