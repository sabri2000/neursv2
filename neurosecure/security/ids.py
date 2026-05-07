# security/ids.py
from database.db import get_db_connection
from datetime import datetime, timedelta
import threading
import time

class IntrusionDetectionSystem:
    """Système de détection d'intrusions"""
    
    def __init__(self):
        self.running = False
        self.thread = None
        self.thresholds = {
            'failed_logins': {'count': 5, 'window': 300, 'action': 'alert'},      # 5 échecs / 5 min
            'bruteforce': {'count': 10, 'window': 300, 'action': 'block'},        # 10 échecs / 5 min
            'suspicious_ips': {'count': 3, 'window': 3600, 'action': 'block'},    # 3 alertes / heure
            'unusual_hours': {'start': 23, 'end': 5, 'action': 'alert'}           # 23h - 5h
        }
    
    def analyze_failed_logins(self):
        """Analyse les tentatives de connexion échouées"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cutoff = datetime.now() - timedelta(seconds=self.thresholds['failed_logins']['window'])
        
        cursor.execute("""
            SELECT ip_address, COUNT(*) as attempts
            FROM SystemLogs
            WHERE action = 'LOGIN_FAILED' 
            AND timestamp > %s
            GROUP BY ip_address
            HAVING attempts >= %s
        """, (cutoff, self.thresholds['failed_logins']['count']))
        
        suspicious_ips = cursor.fetchall()
        cursor.close()
        conn.close()
        
        alerts = []
        for ip in suspicious_ips:
            alerts.append({
                'type': 'MULTIPLE_FAILED_LOGINS',
                'ip': ip['ip_address'],
                'attempts': ip['attempts'],
                'severity': 'high'
            })
        
        return alerts
    
    def analyze_bruteforce(self):
        """Détecte les attaques par force brute"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cutoff = datetime.now() - timedelta(seconds=self.thresholds['bruteforce']['window'])
        
        cursor.execute("""
            SELECT ip_address, COUNT(*) as attempts, 
                   COUNT(DISTINCT user_id) as distinct_users
            FROM SystemLogs
            WHERE action = 'LOGIN_FAILED' 
            AND timestamp > %s
            GROUP BY ip_address
            HAVING attempts >= %s
        """, (cutoff, self.thresholds['bruteforce']['count']))
        
        attacks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        alerts = []
        for attack in attacks:
            alerts.append({
                'type': 'BRUTEFORCE_ATTACK',
                'ip': attack['ip_address'],
                'attempts': attack['attempts'],
                'severity': 'critical'
            })
        
        return alerts
    
    def analyze_suspicious_activity(self):
        """Analyse l'activité suspecte globale"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cutoff = datetime.now() - timedelta(seconds=self.thresholds['suspicious_ips']['window'])
        
        cursor.execute("""
            SELECT ip_address, COUNT(*) as alerts_count
            FROM SystemLogs
            WHERE action IN ('BLOCKED_IP', 'ATTACK_DETECTED')
            AND timestamp > %s
            GROUP BY ip_address
            HAVING alerts_count >= %s
        """, (cutoff, self.thresholds['suspicious_ips']['count']))
        
        suspicious = cursor.fetchall()
        cursor.close()
        conn.close()
        
        alerts = []
        for s in suspicious:
            alerts.append({
                'type': 'SUSPICIOUS_IP_PATTERN',
                'ip': s['ip_address'],
                'alerts_count': s['alerts_count'],
                'severity': 'medium'
            })
        
        return alerts
    
    def check_unusual_hours_access(self, user_id, hour):
        """Vérifie les accès à des heures inhabituelles"""
        if hour >= self.thresholds['unusual_hours']['start'] or hour < self.thresholds['unusual_hours']['end']:
            return {
                'type': 'UNUSUAL_HOURS_ACCESS',
                'user_id': user_id,
                'hour': hour,
                'severity': 'low'
            }
        return None
    
    def create_alert(self, alert_data):
        """Crée une alerte dans la base de données"""
        conn = get_db_connection()
        if not conn:
            return
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO Security_Alerts (alert_type, severity, ip_address, details)
                VALUES (%s, %s, %s, %s)
            """, (
                alert_data['type'],
                alert_data['severity'],
                alert_data.get('ip'),
                str(alert_data)
            ))
            conn.commit()
        except Exception as e:
            print(f"Erreur création alerte: {e}")
        finally:
            cursor.close()
            conn.close()
    
    def run_analysis(self):
        """Exécute une analyse complète"""
        print("🔍 IDS: Lancement de l'analyse de sécurité...")
        
        # Analyser les échecs de connexion
        failed_alerts = self.analyze_failed_logins()
        for alert in failed_alerts:
            self.create_alert(alert)
            print(f"⚠️ ALERTE: {alert['type']} depuis {alert['ip']}")
        
        # Analyser les attaques par brute force
        brute_alerts = self.analyze_bruteforce()
        for alert in brute_alerts:
            self.create_alert(alert)
            print(f"🔴 CRITICAL: {alert['type']} depuis {alert['ip']} - {alert['attempts']} tentatives")
            
            # Bloquer l'IP automatiquement
            from security.waf import WebApplicationFirewall
            WebApplicationFirewall.block_ip(alert['ip'], "Attaque par force brute détectée", 120)
        
        # Analyser les patterns suspects
        suspicious_alerts = self.analyze_suspicious_activity()
        for alert in suspicious_alerts:
            self.create_alert(alert)
            print(f"⚠️ SUSPICIOUS: {alert['type']} depuis {alert['ip']}")
    
    def start_monitoring(self, interval_seconds=60):
        """Démarre la surveillance IDS en arrière-plan"""
        def monitor():
            while self.running:
                self.run_analysis()
                time.sleep(interval_seconds)
        
        self.running = True
        self.thread = threading.Thread(target=monitor, daemon=True)
        self.thread.start()
        print("🚀 IDS démarré - Surveillance des intrusions active")
    
    def stop_monitoring(self):
        """Arrête la surveillance IDS"""
        self.running = False
        print("🛑 IDS arrêté")


# Instance globale
ids = IntrusionDetectionSystem()