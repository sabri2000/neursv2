# monitoring/collector.py
import time
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from monitoring.system_monitor import monitor

if __name__ == "__main__":
    print("=" * 50)
    print("NeuroSecure - System Monitoring Service")
    print("=" * 50)
    
    # Démarrer la collecte toutes les 10 secondes
    monitor.start_background_collection(interval_seconds=10)
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Arrêt du service demandé")
        monitor.stop_background_collection()