# security/rate_limiter.py
from datetime import datetime, timedelta
from database.db import get_db_connection

class RateLimiter:
    """Protection contre les attaques par brute force"""
    
    def __init__(self, max_attempts=5, lockout_minutes=15):
        self.max_attempts = max_attempts
        self.lockout_minutes = lockout_minutes
    
    def is_blocked(self, ip_address, email=None):
        """Vérifie si une IP ou un email est bloqué"""
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor(dictionary=True)
        
        # Vérifie les échecs récents pour cette IP
        cutoff_time = datetime.now() - timedelta(minutes=self.lockout_minutes)
        cursor.execute("""
            SELECT COUNT(*) as attempts FROM SystemLogs 
            WHERE ip_address = %s 
            AND action = 'LOGIN_FAILED' 
            AND timestamp > %s
        """, (ip_address, cutoff_time))
        
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        return result and result['attempts'] >= self.max_attempts
    
    def record_failure(self, ip_address, email):
        """Enregistre un échec de connexion"""
        from database.db import log_system_action
        log_system_action(None, 'LOGIN_FAILED', ip_address, f"Email: {email}")