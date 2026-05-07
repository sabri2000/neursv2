# security/waf.py
import re
from flask import request, abort, jsonify
from functools import wraps
from database.db import get_db_connection
from datetime import datetime, timedelta
import time

class WebApplicationFirewall:
    """Pare-feu applicatif pour protéger contre les attaques web"""
    
    # Patterns de détection
    SQL_INJECTION_PATTERNS = [
        r"(\%27)|(\')|(\-\-)|(\%23)|(#)",
        r"OR\s+\d+\s*=\s*\d+",
        r"UNION\s+SELECT",
        r"DROP\s+TABLE",
        r"INSERT\s+INTO",
        r"DELETE\s+FROM",
        r"UPDATE\s+.*SET",
        r"SELECT\s+.*FROM"
    ]
    
    XSS_PATTERNS = [
        r"<script",
        r"javascript:",
        r"onload=",
        r"onerror=",
        r"alert\(",
        r"<iframe",
        r"<object",
        r"<embed"
    ]
    
    PATH_TRAVERSAL_PATTERNS = [
        r"\.\./",
        r"\.\.\\",
        r"\.\.\%"
    ]
    
    COMMAND_INJECTION_PATTERNS = [
        r";\s*ls",
        r";\s*cat",
        r";\s*dir",
        r"\|\s*cat",
        r"\|\s*ls",
        r"`.*`",
        r"\$\(.*\)"
    ]
    
    @staticmethod
    def detect_sql_injection(data):
        """Détecte les tentatives d'injection SQL"""
        if not data:
            return False
        data = str(data).lower()
        for pattern in WebApplicationFirewall.SQL_INJECTION_PATTERNS:
            if re.search(pattern, data, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def detect_xss(data):
        """Détecte les tentatives XSS"""
        if not data:
            return False
        data = str(data).lower()
        for pattern in WebApplicationFirewall.XSS_PATTERNS:
            if re.search(pattern, data, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def detect_path_traversal(data):
        """Détecte les tentatives de path traversal"""
        if not data:
            return False
        data = str(data).lower()
        for pattern in WebApplicationFirewall.PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, data, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def detect_command_injection(data):
        """Détecte les tentatives d'injection de commandes"""
        if not data:
            return False
        data = str(data).lower()
        for pattern in WebApplicationFirewall.COMMAND_INJECTION_PATTERNS:
            if re.search(pattern, data, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def scan_request():
        """Analyse la requête entrante pour détecter des attaques"""
        threats = []
        
        # Scanner les paramètres GET
        for key, value in request.args.items():
            if WebApplicationFirewall.detect_sql_injection(value):
                threats.append(f"SQL Injection dans paramètre GET '{key}': {value[:50]}")
            if WebApplicationFirewall.detect_xss(value):
                threats.append(f"XSS dans paramètre GET '{key}': {value[:50]}")
            if WebApplicationFirewall.detect_path_traversal(value):
                threats.append(f"Path Traversal dans paramètre GET '{key}': {value[:50]}")
        
        # Scanner les paramètres POST
        if request.form:
            for key, value in request.form.items():
                if WebApplicationFirewall.detect_sql_injection(value):
                    threats.append(f"SQL Injection dans champ POST '{key}': {value[:50]}")
                if WebApplicationFirewall.detect_xss(value):
                    threats.append(f"XSS dans champ POST '{key}': {value[:50]}")
        
        # Scanner les paramètres JSON
        if request.is_json:
            data = request.get_json()
            if data:
                for key, value in data.items():
                    if WebApplicationFirewall.detect_sql_injection(str(value)):
                        threats.append(f"SQL Injection dans JSON '{key}'")
        
        return threats
    
    @staticmethod
    def is_ip_blocked(ip_address):
        """Vérifie si une IP est bloquée"""
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM Blocked_IPs 
            WHERE ip_address = %s AND (expires_at IS NULL OR expires_at > NOW())
        """, (ip_address,))
        blocked = cursor.fetchone() is not None
        cursor.close()
        conn.close()
        return blocked
    
    @staticmethod
    def block_ip(ip_address, reason, duration_minutes=60):
        """Bloque une IP pendant une durée déterminée"""
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        expires_at = datetime.now() + timedelta(minutes=duration_minutes)
        
        try:
            cursor.execute("""
                INSERT INTO Blocked_IPs (ip_address, reason, expires_at)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                reason = VALUES(reason), expires_at = VALUES(expires_at)
            """, (ip_address, reason, expires_at))
            conn.commit()
            return True
        except Exception as e:
            print(f"Erreur blocage IP: {e}")
            return False
        finally:
            cursor.close()
            conn.close()


class RateLimiterAdvanced:
    """Rate Limiting avancé avec compteur par IP et par endpoint"""
    
    def __init__(self):
        self.requests = {}
        self.limits = {
            'login': {'max': 5, 'window': 300},      # 5 tentatives / 5 minutes
            'register': {'max': 3, 'window': 3600},  # 3 inscriptions / heure
            'api': {'max': 100, 'window': 60},       # 100 requêtes / minute
            'default': {'max': 60, 'window': 60}     # 60 requêtes / minute
        }
    
    def check_rate_limit(self, ip_address, endpoint_type='default'):
        """Vérifie si le rate limit est dépassé"""
        now = time.time()
        key = f"{ip_address}:{endpoint_type}"
        
        limit = self.limits.get(endpoint_type, self.limits['default'])
        max_requests = limit['max']
        window = limit['window']
        
        if key not in self.requests:
            self.requests[key] = []
        
        # Nettoyer les anciennes requêtes
        self.requests[key] = [t for t in self.requests[key] if now - t < window]
        
        if len(self.requests[key]) >= max_requests:
            return False
        
        self.requests[key].append(now)
        return True
    
    def get_remaining(self, ip_address, endpoint_type='default'):
        """Retourne le nombre de requêtes restantes"""
        now = time.time()
        key = f"{ip_address}:{endpoint_type}"
        
        limit = self.limits.get(endpoint_type, self.limits['default'])
        max_requests = limit['max']
        
        if key not in self.requests:
            return max_requests
        
        active = [t for t in self.requests[key] if now - t < limit['window']]
        return max(0, max_requests - len(active))


def waf_protected(endpoint_type='default'):
    """Décorateur pour protéger les endpoints avec le WAF"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip_address = request.remote_addr
            
            # Vérifier si l'IP est bloquée
            if WebApplicationFirewall.is_ip_blocked(ip_address):
                return jsonify({
                    'error': 'Votre IP a été bloquée pour activité suspecte',
                    'status': 403
                }), 403
            
            # Scanner la requête pour détecter des attaques
            threats = WebApplicationFirewall.scan_request()
            
            if threats:
                # Enregistrer la menace
                from database.db import log_system_action
                for threat in threats:
                    log_system_action(None, 'ATTACK_DETECTED', ip_address, threat)
                
                # Bloquer si menace critique
                if 'SQL Injection' in str(threats) or 'Command Injection' in str(threats):
                    WebApplicationFirewall.block_ip(ip_address, "Tentative d'attaque détectée", 120)
                    return jsonify({'error': 'Requête bloquée pour raison de sécurité'}), 403
                
                return jsonify({'error': 'Requête suspecte détectée'}), 400
            
            # Vérifier le rate limit
            rate_limiter = RateLimiterAdvanced()
            if not rate_limiter.check_rate_limit(ip_address, endpoint_type):
                # Bloquer l'IP après trop de tentatives
                WebApplicationFirewall.block_ip(ip_address, "Rate limit dépassé", 30)
                return jsonify({'error': 'Trop de requêtes. IP bloquée temporairement.'}), 429
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator