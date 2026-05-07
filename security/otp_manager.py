# security/otp_manager.py
import random
from datetime import datetime, timedelta
from database.db import get_db_connection

class OTPManager:
    def __init__(self):
        self.code_length = 6
        self.expiry_minutes = 5
        self.max_attempts = 3
        self.cooldown_seconds = 60
    
    def generate_otp(self):
        """Génère un code à 6 chiffres"""
        return ''.join(str(random.randint(0, 9)) for _ in range(self.code_length))
    
    def can_request_otp(self, email):
        """Vérifie anti-spam (cooldown entre envois)"""
        conn = get_db_connection()
        if not conn:
            return True, "OK"
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT created_at FROM otp_codes 
            WHERE email = %s 
            ORDER BY created_at DESC LIMIT 1
        """, (email,))
        
        last = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if last and last['created_at']:
            diff = datetime.now() - last['created_at']
            if diff.total_seconds() < self.cooldown_seconds:
                remaining = int(self.cooldown_seconds - diff.total_seconds())
                return False, f"Attendez {remaining} secondes"
        
        return True, "OK"
    
    def store_otp_in_db(self, email, otp_code):
        """Stocke l'OTP en base"""
        conn = get_db_connection()
        if not conn:
            return False
        
        try:
            cursor = conn.cursor()
            expires_at = datetime.now() + timedelta(minutes=self.expiry_minutes)
            
            # Supprimer anciens OTP non utilisés
            cursor.execute("DELETE FROM otp_codes WHERE email = %s AND is_used = 0", (email,))
            
            # Insérer nouveau
            cursor.execute("""
                INSERT INTO otp_codes (email, otp_code, expires_at, attempts)
                VALUES (%s, %s, %s, 0)
            """, (email, otp_code, expires_at))
            
            conn.commit()
            cursor.close()
            conn.close()
            return True
        except Exception as e:
            print(f"❌ store_otp: {e}")
            return False
    
    def verify_otp(self, email, code):
        """Vérifie le code OTP"""
        conn = get_db_connection()
        if not conn:
            return False, "Erreur technique", None
        
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT * FROM otp_codes 
            WHERE email = %s AND is_used = 0 AND expires_at > NOW()
            ORDER BY created_at DESC LIMIT 1
        """, (email,))
        
        otp = cursor.fetchone()
        
        if not otp:
            cursor.close()
            conn.close()
            return False, "Code invalide ou expiré", None
        
        if otp['attempts'] >= self.max_attempts:
            cursor.close()
            conn.close()
            return False, "Trop de tentatives", None
        
        if otp['otp_code'] != code:
            cursor.execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE id = %s", (otp['id'],))
            conn.commit()
            cursor.close()
            conn.close()
            remaining = self.max_attempts - (otp['attempts'] + 1)
            return False, f"Code incorrect. {remaining} tentative(s)", None
        
        # Code valide
        cursor.execute("UPDATE otp_codes SET is_used = 1 WHERE id = %s", (otp['id'],))
        conn.commit()
        
        # Récupérer infos utilisateur
        from models.user import User
        user_data = User.find_by_email(email)
        
        cursor.close()
        conn.close()
        
        return True, "Code valide", user_data

otp_manager = OTPManager()