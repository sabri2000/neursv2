# =====================================================
# security/firewall.py - Intelligent Firewall System (WAF + IDS)
# Version corrigée - Avec whitelist pour localhost
# =====================================================
import re
import time
from functools import wraps
from datetime import datetime, timedelta
from flask import request, jsonify, g, current_app
from flask_login import current_user
from database.db import get_db_connection

# =====================================================
# 📋 WHITELIST IPS - NE JAMAIS BLOQUER
# =====================================================

WHITELIST_IPS = [
    '127.0.0.1',      # localhost
    '::1',            # IPv6 localhost
    'localhost',      # nom d'hôte
]

def is_whitelisted(ip_address):
    """Vérifie si une IP est dans la liste blanche"""
    return ip_address in WHITELIST_IPS

# =====================================================
# 🔐 WEB APPLICATION FIREWALL (WAF) - COEUR
# =====================================================

class WebApplicationFirewall:
    """Pare-feu applicatif intelligent avec détection avancée"""
    
    # Patterns d'attaque (plus stricts)
    SQL_INJECTION_PATTERNS = [
        r"(?i)(\bOR\s+\d+\s*=\s*\d+\b)",
        r"(?i)(\bUNION\s+SELECT\b)",
        r"(?i)(\bDROP\s+TABLE\b)",
        r"(?i)(\bINSERT\s+INTO\b)",
        r"(?i)(\bDELETE\s+FROM\b)",
        r"(?i)(\bUPDATE\s+.*SET\b)",
        r"(?i)(\bSELECT\s+.*\bFROM\b)",
        r"(?i)(xp_cmdshell)",
        r"(?i)(\bexec\s*\()",
    ]
    
    XSS_PATTERNS = [
        r"(?i)(<script)",
        r"(?i)(javascript:)",
        r"(?i)(onload=)",
        r"(?i)(onerror=)",
        r"(?i)(alert\()",
        r"(?i)(<iframe)",
        r"(?i)(<object)",
        r"(?i)(<embed)",
        r"(?i)(<img\s+src)",
    ]
    
    PATH_TRAVERSAL_PATTERNS = [
        r"\.\./",
        r"\.\.\\",
    ]
    
    COMMAND_INJECTION_PATTERNS = [
        r"(?i)(;\s*ls\b)",
        r"(?i)(;\s*cat\b)",
        r"(?i)(;\s*dir\b)",
        r"(?i)(\|\s*cat\b)",
        r"(?i)(\|\s*ls\b)",
        r"(?i)(`.*`)",
        r"(?i)(\$\(.*\))",
    ]
    
    BAD_USER_AGENTS = [
        "sqlmap",
        "nikto",
        "nmap",
        "burp",
        "wget",
        "curl",
        "python-requests",
    ]
    
    def __init__(self):
        self.blocked_ips_cache = {}
        self.request_history = {}
        self.risk_scores = {}
    
    @staticmethod
    def detect_attack(data, strict=False):
        """Détection multi-couches des attaques"""
        if not data:
            return {'detected': False, 'type': None, 'pattern': None}
        
        data_str = str(data).lower()
        
        # SQL Injection - Moins strict pour éviter faux positifs
        for pattern in WebApplicationFirewall.SQL_INJECTION_PATTERNS:
            if re.search(pattern, data_str, re.IGNORECASE):
                # Ignorer les mots simples comme "or" isolé
                if pattern == r"(?i)(\bOR\s+\d+\s*=\s*\d+\b)" and not re.search(r"or\s+\d+\s*=\s*\d+", data_str):
                    continue
                return {'detected': True, 'type': 'SQL_INJECTION', 'pattern': pattern}
        
        # XSS
        for pattern in WebApplicationFirewall.XSS_PATTERNS:
            if re.search(pattern, data_str, re.IGNORECASE):
                return {'detected': True, 'type': 'XSS', 'pattern': pattern}
        
        # Path Traversal
        for pattern in WebApplicationFirewall.PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, data_str, re.IGNORECASE):
                return {'detected': True, 'type': 'PATH_TRAVERSAL', 'pattern': pattern}
        
        # Command Injection
        for pattern in WebApplicationFirewall.COMMAND_INJECTION_PATTERNS:
            if re.search(pattern, data_str, re.IGNORECASE):
                return {'detected': True, 'type': 'COMMAND_INJECTION', 'pattern': pattern}
        
        return {'detected': False, 'type': None, 'pattern': None}
    
    @staticmethod
    def scan_request():
        """Analyse complète de la requête"""
        threats = []
        risk_score = 0
        
        # Scanner le JSON (priorité pour chatbot)
        if request.is_json:
            try:
                data = request.get_json()
                if data:
                    for key, value in data.items():
                        # Ignorer les symptômes du chatbot
                        if key == 'symptoms' or key == 'message':
                            continue
                        result = WebApplicationFirewall.detect_attack(str(value))
                        if result['detected']:
                            threats.append({
                                'location': f'JSON[{key}]',
                                'type': result['type'],
                                'value': str(value)[:100],
                                'pattern': result['pattern']
                            })
                            risk_score += 30
            except:
                pass
        
        # Scanner les paramètres GET
        for key, value in request.args.items():
            result = WebApplicationFirewall.detect_attack(value)
            if result['detected']:
                threats.append({
                    'location': f'GET[{key}]',
                    'type': result['type'],
                    'value': value[:100],
                    'pattern': result['pattern']
                })
                risk_score += 30
        
        # Scanner les paramètres POST
        if request.form:
            for key, value in request.form.items():
                result = WebApplicationFirewall.detect_attack(value)
                if result['detected']:
                    threats.append({
                        'location': f'POST[{key}]',
                        'type': result['type'],
                        'value': value[:100],
                        'pattern': result['pattern']
                    })
                    risk_score += 30
        
        # Scanner les headers
        user_agent = request.headers.get('User-Agent', '')
        for bad_ua in WebApplicationFirewall.BAD_USER_AGENTS:
            if bad_ua.lower() in user_agent.lower():
                threats.append({
                    'location': 'User-Agent',
                    'type': 'SUSPICIOUS_USER_AGENT',
                    'value': user_agent[:100],
                    'pattern': bad_ua
                })
                risk_score += 20
        
        return {
            'threats': threats,
            'risk_score': min(risk_score, 100),
            'is_malicious': len(threats) > 0 and risk_score >= 50
        }


# =====================================================
# 🧠 INTELLIGENT DETECTION SYSTEM (IDS)
# =====================================================

class IntrusionDetectionSystem:
    """Système de détection d'intrusions comportemental"""
    
    def __init__(self):
        self.ip_behavior = {}
    
    def update_behavior(self, ip_address, action, details=None):
        """Met à jour le comportement d'une IP"""
        now = time.time()
        
        if ip_address not in self.ip_behavior:
            self.ip_behavior[ip_address] = {
                'first_seen': now,
                'requests': [],
                'failed_logins': 0,
                'attacks_detected': 0,
                'risk_score': 0
            }
        
        behavior = self.ip_behavior[ip_address]
        behavior['requests'].append(now)
        
        # Nettoyer l'historique (garder 5 dernières minutes)
        cutoff = now - 300
        behavior['requests'] = [t for t in behavior['requests'] if t > cutoff]
        
        if action == 'LOGIN_FAILED':
            behavior['failed_logins'] += 1
            behavior['risk_score'] += 10
        
        elif action == 'ATTACK_DETECTED':
            behavior['attacks_detected'] += 1
            behavior['risk_score'] += 30
        
        elif action == 'SUSPICIOUS_PATTERN':
            behavior['risk_score'] += 15
        
        return behavior['risk_score']
    
    def get_risk_level(self, ip_address):
        """Retourne le niveau de risque d'une IP"""
        if ip_address not in self.ip_behavior:
            return 'low', 0
        
        score = self.ip_behavior[ip_address]['risk_score']
        
        if score >= 80:
            return 'critical', score
        elif score >= 50:
            return 'high', score
        elif score >= 25:
            return 'medium', score
        else:
            return 'low', score
    
    def should_block(self, ip_address):
        """Détermine si une IP doit être bloquée"""
        level, score = self.get_risk_level(ip_address)
        
        if level == 'critical':
            return True, f"Risque critique: {score} points"
        
        if ip_address in self.ip_behavior:
            behavior = self.ip_behavior[ip_address]
            if behavior['failed_logins'] >= 5:
                return True, f"Trop de tentatives échouées: {behavior['failed_logins']}"
            if behavior['attacks_detected'] >= 3:
                return True, f"Trop d'attaques détectées: {behavior['attacks_detected']}"
        
        return False, None
    
    def reset_behavior(self, ip_address):
        """Réinitialise le comportement d'une IP"""
        if ip_address in self.ip_behavior:
            del self.ip_behavior[ip_address]


# =====================================================
# 🚫 IP BLOCKING MANAGER
# =====================================================

class IPBlockingManager:
    """Gestionnaire de blocage d'IPs"""
    
    @staticmethod
    def is_blocked(ip_address):
        """Vérifie si une IP est bloquée"""
        # Whitelist - jamais bloqué
        if is_whitelisted(ip_address):
            return False
        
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
    def block_ip(ip_address, reason, duration_minutes=60, risk_score=0):
        """Bloque une IP automatiquement"""
        # Ne pas bloquer localhost
        if is_whitelisted(ip_address):
            return False
        
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        expires_at = datetime.now() + timedelta(minutes=duration_minutes)
        
        cursor.execute("SELECT 1 FROM Blocked_IPs WHERE ip_address = %s", (ip_address,))
        if cursor.fetchone():
            cursor.execute("""
                UPDATE Blocked_IPs 
                SET reason = %s, expires_at = %s, blocked_at = NOW()
                WHERE ip_address = %s
            """, (reason, expires_at, ip_address))
        else:
            cursor.execute("""
                INSERT INTO Blocked_IPs (ip_address, reason, expires_at)
                VALUES (%s, %s, %s)
            """, (ip_address, reason, expires_at))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        # Logger le blocage
        from database.db import log_system_action
        log_system_action(None, 'BLOCKED_IP', ip_address, f"Auto-block: {reason}")
        
        return True
    
    @staticmethod
    def unblock_ip(ip_address):
        """Débloque une IP"""
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Blocked_IPs WHERE ip_address = %s", (ip_address,))
        conn.commit()
        cursor.close()
        conn.close()
        
        from database.db import log_system_action
        log_system_action(None, 'IP_UNBLOCKED', ip_address, "IP débloquée")
        
        return True
    
    @staticmethod
    def get_blocked_ips():
        """Récupère la liste des IPs bloquées"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT * FROM Blocked_IPs 
            WHERE expires_at IS NULL OR expires_at > NOW()
            ORDER BY blocked_at DESC
        """)
        ips = cursor.fetchall()
        cursor.close()
        conn.close()
        return ips


# =====================================================
# 🔧 MIDDLEWARE FLASK
# =====================================================

# Instances globales
waf = WebApplicationFirewall()
ids = IntrusionDetectionSystem()
ip_manager = IPBlockingManager()

# Chemins à ignorer (pas de vérification firewall)
IGNORED_PATHS = [
    '/static/',
    '/ai/api/quick-analyze',
    '/ai/chatbot',
    '/auth/login',
    '/auth/register',
    '/health',
]

def firewall_middleware():
    """Middleware exécuté avant chaque requête - Version corrigée"""
    ip_address = request.remote_addr
    
    # 1. LISTE BLANCHE - JAMAIS BLOQUER
    if is_whitelisted(ip_address):
        return None
    
    # 2. IGNORER LES ROUTES NON CRITIQUES
    for path in IGNORED_PATHS:
        if request.path.startswith(path):
            return None
    
    # 3. VÉRIFIER SI IP EST DÉJÀ BLOQUÉE
    if ip_manager.is_blocked(ip_address):
        from database.db import log_system_action
        log_system_action(None, 'BLOCKED_REQUEST', ip_address, f"Requête bloquée vers {request.path}")
        return jsonify({
            'error': 'Accès refusé. Votre IP a été bloquée.',
            'status': 403,
            'message': 'Contactez l\'administrateur'
        }), 403
    
    # 4. ANALYSER LA REQUÊTE
    scan_result = waf.scan_request()
    
    # 5. SI ATTAQUE DÉTECTÉE
    if scan_result['is_malicious']:
        ids.update_behavior(ip_address, 'ATTACK_DETECTED', scan_result['threats'])
        
        # Logger l'attaque
        from database.db import log_system_action
        for threat in scan_result['threats']:
            log_system_action(
                None, 
                'ATTACK_DETECTED', 
                ip_address, 
                f"Type: {threat['type']} | Location: {threat['location']}"
            )
        
        # Vérifier si blocage nécessaire
        risk_level, risk_score = ids.get_risk_level(ip_address)
        
        if risk_level == 'critical':
            ip_manager.block_ip(
                ip_address, 
                f"Attaque détectée: {scan_result['threats'][0]['type'] if scan_result['threats'] else 'Unknown'}",
                duration_minutes=120
            )
            return jsonify({'error': 'Requête bloquée - Activité suspecte détectée'}), 403
        
        return jsonify({'error': 'Requête suspecte détectée'}), 400
    
    # 6. VÉRIFIER LE RATE LIMITING
    request_rate = len(ids.ip_behavior.get(ip_address, {}).get('requests', []))
    if request_rate > 80:
        ids.update_behavior(ip_address, 'SUSPICIOUS_PATTERN', f"Rate limit: {request_rate} req/min")
        if request_rate > 120:
            ip_manager.block_ip(ip_address, "Rate limit excessif", duration_minutes=30)
            return jsonify({'error': 'Trop de requêtes - IP bloquée temporairement'}), 429
    
    return None


# =====================================================
# 📊 STATISTICS & DASHBOARD
# =====================================================

class SecurityStatistics:
    """Statistiques de sécurité pour le dashboard admin"""
    
    @staticmethod
    def get_attack_stats(days=7):
        """Statistiques des attaques des X derniers jours"""
        conn = get_db_connection()
        if not conn:
            return {'attacks_by_type': [], 'attacks_by_day': [], 'top_attackers': []}
        
        cursor = conn.cursor(dictionary=True)
        
        # Attaques par type
        cursor.execute("""
            SELECT 
                SUBSTRING_INDEX(SUBSTRING_INDEX(details, 'Type: ', -1), ' |', 1) as attack_type,
                COUNT(*) as count
            FROM SystemLogs
            WHERE action = 'ATTACK_DETECTED'
            AND timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
            GROUP BY attack_type
            ORDER BY count DESC
            LIMIT 10
        """, (days,))
        attacks_by_type = cursor.fetchall()
        
        # Attaques par jour
        cursor.execute("""
            SELECT 
                DATE(timestamp) as date,
                COUNT(*) as count
            FROM SystemLogs
            WHERE action = 'ATTACK_DETECTED'
            AND timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
            GROUP BY DATE(timestamp)
            ORDER BY date ASC
        """, (days,))
        attacks_by_day = cursor.fetchall()
        
        # Top IPs attaquantes
        cursor.execute("""
            SELECT 
                ip_address,
                COUNT(*) as attack_count,
                MAX(timestamp) as last_attack
            FROM SystemLogs
            WHERE action = 'ATTACK_DETECTED'
            AND timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
            GROUP BY ip_address
            ORDER BY attack_count DESC
            LIMIT 10
        """, (days,))
        top_attackers = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            'attacks_by_type': attacks_by_type,
            'attacks_by_day': attacks_by_day,
            'top_attackers': top_attackers
        }
    
    @staticmethod
    def get_firewall_status():
        """Statut du firewall"""
        blocked_ips = ip_manager.get_blocked_ips()
        
        conn = get_db_connection()
        if not conn:
            return {'blocked_ips_count': len(blocked_ips), 'attacks_24h': 0, 'waf_active': True, 'ids_active': True}
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM SystemLogs
            WHERE action IN ('ATTACK_DETECTED', 'BLOCKED_IP')
            AND timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """)
        attacks_24h = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        
        return {
            'blocked_ips_count': len(blocked_ips),
            'attacks_24h': attacks_24h,
            'waf_active': True,
            'ids_active': True
        }