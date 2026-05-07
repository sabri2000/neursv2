# monitoring/system_monitor.py
import psutil
import platform
from datetime import datetime
from database.db import get_db_connection
import time

class SystemMonitor:
    """Surveillance des ressources système"""
    
    # Seuils d'alerte
    THRESHOLDS = {
        'cpu': {'warning': 75, 'critical': 90},
        'ram': {'warning': 70, 'critical': 85},
        'disk': {'warning': 80, 'critical': 90}
    }
    
    @staticmethod
    def get_cpu_usage():
        """Récupère l'utilisation CPU en pourcentage"""
        return psutil.cpu_percent(interval=1)
    
    @staticmethod
    def get_ram_usage():
        """Récupère l'utilisation RAM"""
        ram = psutil.virtual_memory()
        return {
            'percent': ram.percent,
            'used_mb': ram.used / (1024 * 1024),
            'total_mb': ram.total / (1024 * 1024),
            'available_mb': ram.available / (1024 * 1024)
        }
    
    @staticmethod
    def get_disk_usage():
        """Récupère l'utilisation du disque"""
        disk = psutil.disk_usage('/')
        return {
            'percent': disk.percent,
            'used_gb': disk.used / (1024 ** 3),
            'total_gb': disk.total / (1024 ** 3),
            'free_gb': disk.free / (1024 ** 3)
        }
    
    @staticmethod
    def get_system_info():
        """Informations générales du système"""
        return {
            'hostname': platform.node(),
            'os': platform.system(),
            'os_version': platform.release(),
            'python_version': platform.python_version(),
            'cpu_count': psutil.cpu_count(),
            'uptime': time.time() - psutil.boot_time()
        }
    
    @staticmethod
    def check_alerts(cpu_percent, ram_percent, disk_percent):
        """Vérifie les seuils et retourne le niveau d'alerte"""
        status = 'normal'
        alerts = []
        
        if cpu_percent >= SystemMonitor.THRESHOLDS['cpu']['critical']:
            status = 'critical'
            alerts.append(f"CPU critique: {cpu_percent}%")
        elif cpu_percent >= SystemMonitor.THRESHOLDS['cpu']['warning']:
            if status != 'critical':
                status = 'warning'
            alerts.append(f"CPU élevé: {cpu_percent}%")
        
        if ram_percent >= SystemMonitor.THRESHOLDS['ram']['critical']:
            status = 'critical'
            alerts.append(f"Mémoire critique: {ram_percent}%")
        elif ram_percent >= SystemMonitor.THRESHOLDS['ram']['warning']:
            if status != 'critical':
                status = 'warning'
            alerts.append(f"Mémoire élevée: {ram_percent}%")
        
        if disk_percent >= SystemMonitor.THRESHOLDS['disk']['critical']:
            status = 'critical'
            alerts.append(f"Disque critique: {disk_percent}%")
        elif disk_percent >= SystemMonitor.THRESHOLDS['disk']['warning']:
            if status != 'critical':
                status = 'warning'
            alerts.append(f"Disque élevé: {disk_percent}%")
        
        return status, alerts
    
    @staticmethod
    def collect_metrics():
        """Collecte toutes les métriques système"""
        cpu = SystemMonitor.get_cpu_usage()
        ram = SystemMonitor.get_ram_usage()
        disk = SystemMonitor.get_disk_usage()
        
        status, alerts = SystemMonitor.check_alerts(
            cpu, ram['percent'], disk['percent']
        )
        
        return {
            'cpu_percent': cpu,
            'ram_percent': ram['percent'],
            'ram_used_mb': ram['used_mb'],
            'ram_total_mb': ram['total_mb'],
            'disk_percent': disk['percent'],
            'disk_used_gb': disk['used_gb'],
            'disk_total_gb': disk['total_gb'],
            'status': status,
            'alert_message': ' | '.join(alerts) if alerts else None,
            'timestamp': datetime.now()
        }
    
    @staticmethod
    def save_metrics(metrics):
        """Sauvegarde les métriques dans la base de données"""
        conn = get_db_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO SystemMetrics 
                (cpu_percent, ram_percent, ram_used_mb, ram_total_mb, 
                 disk_percent, disk_used_gb, disk_total_gb, status, alert_message)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                metrics['cpu_percent'],
                metrics['ram_percent'],
                metrics['ram_used_mb'],
                metrics['ram_total_mb'],
                metrics['disk_percent'],
                metrics['disk_used_gb'],
                metrics['disk_total_gb'],
                metrics['status'],
                metrics['alert_message']
            ))
            conn.commit()
            return True
        except Exception as e:
            print(f"Erreur sauvegarde métriques: {e}")
            return False
        finally:
            cursor.close()
            conn.close()
    
    @staticmethod
    def get_recent_metrics(hours=24):
        """Récupère les métriques des dernières heures"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT * FROM SystemMetrics 
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL %s HOUR)
            ORDER BY timestamp ASC
        """, (hours,))
        metrics = cursor.fetchall()
        cursor.close()
        conn.close()
        return metrics
    
    @staticmethod
    def get_latest_metric():
        """Récupère la dernière métrique"""
        conn = get_db_connection()
        if not conn:
            return None
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT * FROM SystemMetrics 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        metric = cursor.fetchone()
        cursor.close()
        conn.close()
        return metric
    
    @staticmethod
    def get_statistics():
        """Récupère les statistiques agrégées"""
        conn = get_db_connection()
        if not conn:
            return {}
        
        cursor = conn.cursor(dictionary=True)
        
        # Moyennes des dernières 24h
        cursor.execute("""
            SELECT 
                AVG(cpu_percent) as avg_cpu,
                AVG(ram_percent) as avg_ram,
                AVG(disk_percent) as avg_disk,
                MAX(cpu_percent) as max_cpu,
                MAX(ram_percent) as max_ram,
                COUNT(CASE WHEN status = 'critical' THEN 1 END) as critical_alerts,
                COUNT(CASE WHEN status = 'warning' THEN 1 END) as warning_alerts
            FROM SystemMetrics 
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """)
        stats = cursor.fetchone()
        
        cursor.close()
        conn.close()
        return stats