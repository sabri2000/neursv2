# monitoring/system_monitor.py
import psutil
import platform
import time
from datetime import datetime
from database.db import get_db_connection
import threading

class SystemMonitor:
    """Collecteur de métriques système temps réel"""
    
    THRESHOLDS = {
        'cpu': {'warning': 75, 'critical': 90},
        'ram': {'warning': 70, 'critical': 85},
        'disk': {'warning': 80, 'critical': 90}
    }
    
    _instance = None
    _running = False
    _thread = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @staticmethod
    def get_cpu_usage():
        return psutil.cpu_percent(interval=1)
    
    @staticmethod
    def get_ram_usage():
        ram = psutil.virtual_memory()
        return {
            'percent': ram.percent,
            'used_mb': ram.used / (1024 * 1024),
            'total_mb': ram.total / (1024 * 1024),
            'available_mb': ram.available / (1024 * 1024)
        }
    
    @staticmethod
    def get_disk_usage():
        disk = psutil.disk_usage('/')
        return {
            'percent': disk.percent,
            'used_gb': disk.used / (1024 ** 3),
            'total_gb': disk.total / (1024 ** 3),
            'free_gb': disk.free / (1024 ** 3)
        }
    
    @staticmethod
    def get_system_info():
        boot_time = psutil.boot_time()
        uptime = time.time() - boot_time
        return {
            'hostname': platform.node(),
            'os': platform.system(),
            'os_version': platform.release(),
            'python_version': platform.python_version(),
            'cpu_count': psutil.cpu_count(),
            'uptime': uptime,
            'uptime_days': int(uptime // 86400),
            'uptime_hours': int((uptime % 86400) // 3600),
            'uptime_minutes': int((uptime % 3600) // 60)
        }
    
    @staticmethod
    def check_alerts(cpu_percent, ram_percent, disk_percent):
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
                INSERT INTO system_metrics 
                (cpu_percent, ram_percent, ram_used_mb, ram_total_mb, 
                 disk_percent, disk_used_gb, disk_total_gb, status, alert_message)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                metrics['cpu_percent'], metrics['ram_percent'],
                metrics['ram_used_mb'], metrics['ram_total_mb'],
                metrics['disk_percent'], metrics['disk_used_gb'],
                metrics['disk_total_gb'], metrics['status'], metrics['alert_message']
            ))
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ Erreur sauvegarde: {e}")
            return False
        finally:
            cursor.close()
            conn.close()
    
    @staticmethod
    def get_latest_metric():
        """Récupère la dernière métrique"""
        conn = get_db_connection()
        if not conn:
            return None
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM system_metrics ORDER BY timestamp DESC LIMIT 1")
        metric = cursor.fetchone()
        cursor.close()
        conn.close()
        return metric
    
    @staticmethod
    def get_recent_metrics(hours=24):
        """Récupère l'historique des métriques"""
        conn = get_db_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT * FROM system_metrics 
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL %s HOUR)
            ORDER BY timestamp ASC
        """, (hours,))
        metrics = cursor.fetchall()
        cursor.close()
        conn.close()
        return metrics
    
    @staticmethod
    def get_statistics(hours=24):
        """Récupère les statistiques agrégées"""
        conn = get_db_connection()
        if not conn:
            return {}
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                AVG(cpu_percent) as avg_cpu,
                AVG(ram_percent) as avg_ram,
                AVG(disk_percent) as avg_disk,
                MAX(cpu_percent) as max_cpu,
                MAX(ram_percent) as max_ram,
                COUNT(CASE WHEN status = 'critical' THEN 1 END) as critical_alerts,
                COUNT(CASE WHEN status = 'warning' THEN 1 END) as warning_alerts
            FROM system_metrics 
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL %s HOUR)
        """, (hours,))
        stats = cursor.fetchone()
        cursor.close()
        conn.close()
        return stats
    
    def start_background_collection(self, interval_seconds=10):
        """Démarre la collecte automatique en arrière-plan"""
        if self._running:
            print("⚠️ Monitoring déjà actif")
            return
        
        self._running = True
        
        def collect_loop():
            print("🚀 Démarrage du monitoring temps réel...")
            while self._running:
                try:
                    metrics = self.collect_metrics()
                    self.save_metrics(metrics)
                    status_icon = "✅" if metrics['status'] == 'normal' else "⚠️" if metrics['status'] == 'warning' else "🔴"
                    print(f"{status_icon} CPU: {metrics['cpu_percent']}% | RAM: {metrics['ram_percent']}% | DISK: {metrics['disk_percent']}%")
                    
                    if metrics['alert_message']:
                        print(f"   ALERTE: {metrics['alert_message']}")
                except Exception as e:
                    print(f"❌ Erreur collecte: {e}")
                
                time.sleep(interval_seconds)
        
        self._thread = threading.Thread(target=collect_loop, daemon=True)
        self._thread.start()
    
    def stop_background_collection(self):
        """Arrête la collecte automatique"""
        self._running = False
        print("🛑 Monitoring arrêté")


# Instance globale
monitor = SystemMonitor()