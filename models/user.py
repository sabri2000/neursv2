# models/user.py
from flask_login import UserMixin
from database.db import get_db_connection
import mysql.connector

class User(UserMixin):
    
    def __init__(self, user_id, email, role, is_active=True):
        self.id = user_id  # Flask-Login utilise 'id'
        self.user_id = user_id  # Pour compatibilité, mais utilisez self.id
        self.email = email
        self.role = role
        self._is_active = is_active
    
    @property
    def is_active(self):
        return self._is_active
    
    @is_active.setter
    def is_active(self, value):
        self._is_active = value
    
    @staticmethod
    def get(user_id):
        conn = get_db_connection()
        if not conn:
            return None
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT user_id, email, role, is_active FROM users WHERE user_id = %s", (user_id,))
            user_data = cursor.fetchone()
            cursor.close()
            if user_data:
                return User(
                    user_id=user_data['user_id'],
                    email=user_data['email'],
                    role=user_data['role'],
                    is_active=user_data['is_active']
                )
            return None
        except Exception as e:
            print(f"Erreur: {e}")
            return None
        finally:
            conn.close()
    
    @staticmethod
    def find_by_email(email):
        conn = get_db_connection()
        if not conn:
            return None
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT user_id, email, password_hash, role, is_active FROM users WHERE email = %s", (email,))
            user_data = cursor.fetchone()
            cursor.close()
            return user_data
        except Exception as e:
            print(f"Erreur: {e}")
            return None
        finally:
            conn.close()
    
    def has_role(self, required_role):
        if required_role == 'admin':
            return self.role == 'admin'
        elif required_role == 'doctor':
            return self.role in ['doctor', 'admin']
        elif required_role == 'patient':
            return self.role in ['patient', 'doctor', 'admin']
        return False
    
    def get_id(self):
        """Requis par Flask-Login"""
        return str(self.id)