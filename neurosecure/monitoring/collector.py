# monitoring/collector.py
import time
import schedule
from system_monitor import SystemMonitor

def collect_and_save():
    """Collecte et sauvegarde les métriques"""
    print("📊 Collecte des métriques système...")
    metrics = SystemMonitor.collect_metrics()
    
    if SystemMonitor.save_metrics(metrics):
        status_emoji = "✅" if metrics['status'] == 'normal' else "⚠️" if metrics['status'] == 'warning' else "🔴"
        print(f"{status_emoji} CPU: {metrics['cpu_percent']}% | RAM: {metrics['ram_percent']}% | Disque: {metrics['disk_percent']}%")
        
        if metrics['alert_message']:
            print(f"   ALERTE: {metrics['alert_message']}")
    else:
        print("❌ Erreur lors de la sauvegarde")

def start_monitoring(interval_minutes=5):
    """Démarre la surveillance périodique"""
    print(f"🚀 Démarrage du monitoring système (intervalle: {interval_minutes} minutes)")
    
    # Collecte immédiate
    collect_and_save()
    
    # Planification
    schedule.every(interval_minutes).minutes.do(collect_and_save)
    
    while True:
        schedule.run_pending()
        time.sleep(60)

if __name__ == "__main__":
    start_monitoring()