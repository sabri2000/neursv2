# ai/analysis.py - Module complet d'analyse pour NeuroSecure
import mysql.connector
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict, Counter
import logging
import json

logger = logging.getLogger(__name__)

class NeuroSecureAnalyzer:
    """Analyseur de données pour NeuroSecure Hospital System"""
    
    def __init__(self, db_config):
        """
        Initialise l'analyseur avec la configuration DB
        
        Args:
            db_config: Dictionnaire avec les paramètres de connexion DB
        """
        self.db_config = db_config
        
    def get_connection(self):
        """Crée une connexion à la base de données"""
        return mysql.connector.connect(**self.db_config)
    
    # ============ ANALYSE DES RENDEZ-VOUS ============
    
    def analyze_appointments(self):
        """Analyse complète des rendez-vous"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Statistiques globales
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'scheduled' THEN 1 ELSE 0 END) as scheduled,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) as cancelled,
                SUM(CASE WHEN status = 'no_show' THEN 1 ELSE 0 END) as no_show
            FROM appointments
        """)
        global_stats = cursor.fetchone()
        
        # Rendez-vous par jour (30 jours)
        cursor.execute("""
            SELECT 
                DATE(appointment_date) as date,
                COUNT(*) as count,
                COUNT(DISTINCT patient_id) as unique_patients,
                COUNT(DISTINCT doctor_id) as unique_doctors
            FROM appointments
            WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY DATE(appointment_date)
            ORDER BY date
        """)
        daily_trend = cursor.fetchall()
        
        # Taux d'annulation par médecin
        cursor.execute("""
            SELECT 
                d.doctor_id,
                CONCAT(d.first_name, ' ', d.last_name) as doctor_name,
                COUNT(a.appointment_id) as total_appointments,
                SUM(CASE WHEN a.status = 'cancelled' THEN 1 ELSE 0 END) as cancelled_count,
                SUM(CASE WHEN a.status = 'no_show' THEN 1 ELSE 0 END) as no_show_count
            FROM doctors d
            LEFT JOIN appointments a ON d.doctor_id = a.doctor_id
            GROUP BY d.doctor_id
            HAVING total_appointments > 0
        """)
        doctor_stats = cursor.fetchall()
        
        # Heures de pointe
        cursor.execute("""
            SELECT 
                HOUR(appointment_date) as hour,
                COUNT(*) as count
            FROM appointments
            WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY HOUR(appointment_date)
            ORDER BY hour
        """)
        peak_hours = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Calcul des taux
        total = global_stats['total'] or 1
        cancellation_rate = (global_stats['cancelled'] / total) * 100 if total > 0 else 0
        no_show_rate = (global_stats['no_show'] / total) * 100 if total > 0 else 0
        completion_rate = (global_stats['completed'] / total) * 100 if total > 0 else 0
        
        return {
            'global': global_stats,
            'daily_trend': daily_trend,
            'doctor_stats': doctor_stats,
            'peak_hours': peak_hours,
            'rates': {
                'cancellation': round(cancellation_rate, 2),
                'no_show': round(no_show_rate, 2),
                'completion': round(completion_rate, 2)
            }
        }
    
    def predict_appointments(self, days_ahead=7):
        """Prédiction du nombre de rendez-vous"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Récupérer les données historiques (60 jours)
        cursor.execute("""
            SELECT 
                DATE(appointment_date) as date,
                COUNT(*) as count
            FROM appointments
            WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 60 DAY)
            GROUP BY DATE(appointment_date)
            ORDER BY date
        """)
        historical = cursor.fetchall()
        cursor.close()
        conn.close()
        
        # Valeurs par défaut en cas de données insuffisantes
        default_result = {
            'predictions': [],
            'trend': 'insufficient_data',
            'trend_description': 'données insuffisantes pour la prédiction',
            'recent_avg': 0,
            'previous_avg': 0,
            'confidence': 0
        }
        
        if len(historical) < 14:
            # Générer des prédictions par défaut
            predictions = []
            last_date = datetime.now().date()
            for i in range(1, days_ahead + 1):
                pred_date = last_date + timedelta(days=i)
                predictions.append({
                    'date': pred_date.strftime('%Y-%m-%d'),
                    'predicted_count': 0
                })
            default_result['predictions'] = predictions
            return default_result
        
        # Convertir en DataFrame pour analyse
        df = pd.DataFrame(historical)
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        
        # Calculer la moyenne mobile
        df['ma_7'] = df['count'].rolling(window=7, min_periods=1).mean()
        df['ma_14'] = df['count'].rolling(window=14, min_periods=1).mean()
        
        # Détection de tendance
        recent_avg = df['count'].iloc[-7:].mean()
        previous_avg = df['count'].iloc[-14:-7].mean() if len(df) >= 14 else recent_avg
        
        if recent_avg > previous_avg * 1.1:
            trend = 'up'
            trend_desc = 'en hausse significative'
        elif recent_avg > previous_avg:
            trend = 'slight_up'
            trend_desc = 'en légère hausse'
        elif recent_avg < previous_avg * 0.9:
            trend = 'down'
            trend_desc = 'en baisse significative'
        elif recent_avg < previous_avg:
            trend = 'slight_down'
            trend_desc = 'en légère baisse'
        else:
            trend = 'stable'
            trend_desc = 'stable'
        
        # Prédiction simple (moyenne mobile + tendance)
        last_values = df['count'].iloc[-7:].tolist()
        trend_factor = 1 + (recent_avg - previous_avg) / max(previous_avg, 1) / 7
        
        predictions = []
        last_date = datetime.now().date()
        
        for i in range(1, days_ahead + 1):
            pred_date = last_date + timedelta(days=i)
            # Prédiction basée sur la moyenne des 7 derniers jours ajustée
            predicted = max(0, int(np.mean(last_values) * trend_factor))
            predictions.append({
                'date': pred_date.strftime('%Y-%m-%d'),
                'predicted_count': predicted
            })
            last_values = last_values[1:] + [predicted]
        
        confidence = min(85, 50 + len(historical) / 2)
        
        return {
            'predictions': predictions,
            'trend': trend,
            'trend_description': trend_desc,
            'recent_avg': round(recent_avg, 1),
            'previous_avg': round(previous_avg, 1),
            'confidence': round(confidence, 1)
        }
    
    # ============ ANALYSE DES PATIENTS ============
    
    def analyze_patients(self):
        """Analyse démographique des patients"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Statistiques générales
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                COUNT(CASE WHEN created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY) THEN 1 END) as new_30d,
                COUNT(CASE WHEN created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY) THEN 1 END) as new_7d,
                COUNT(CASE WHEN created_at >= DATE_SUB(NOW(), INTERVAL 1 DAY) THEN 1 END) as new_today
            FROM patients
        """)
        stats = cursor.fetchone()
        
        # Distribution par âge
        cursor.execute("""
            SELECT 
                CASE 
                    WHEN TIMESTAMPDIFF(YEAR, date_of_birth, CURDATE()) < 18 THEN '0-17'
                    WHEN TIMESTAMPDIFF(YEAR, date_of_birth, CURDATE()) BETWEEN 18 AND 30 THEN '18-30'
                    WHEN TIMESTAMPDIFF(YEAR, date_of_birth, CURDATE()) BETWEEN 31 AND 50 THEN '31-50'
                    WHEN TIMESTAMPDIFF(YEAR, date_of_birth, CURDATE()) BETWEEN 51 AND 70 THEN '51-70'
                    ELSE '70+'
                END as age_group,
                COUNT(*) as count
            FROM patients
            WHERE date_of_birth IS NOT NULL
            GROUP BY age_group
            ORDER BY 
                CASE age_group
                    WHEN '0-17' THEN 1
                    WHEN '18-30' THEN 2
                    WHEN '31-50' THEN 3
                    WHEN '51-70' THEN 4
                    ELSE 5
                END
        """)
        age_distribution = cursor.fetchall()
        
        # Distribution par groupe sanguin
        cursor.execute("""
            SELECT 
                COALESCE(blood_type, 'Non renseigne') as blood_type,
                COUNT(*) as count
            FROM patients
            GROUP BY blood_type
            ORDER BY count DESC
        """)
        blood_distribution = cursor.fetchall()
        
        # Nouveaux patients par jour (30 jours)
        cursor.execute("""
            SELECT 
                DATE(created_at) as date,
                COUNT(*) as count
            FROM patients
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY DATE(created_at)
            ORDER BY date
        """)
        registration_trend = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            'stats': stats,
            'age_distribution': age_distribution,
            'blood_distribution': blood_distribution,
            'registration_trend': registration_trend
        }
    
    # ============ ANALYSE DES MÉDECINS ============
    
    def analyze_doctors(self):
        """Analyse de la performance des médecins"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Statistiques générales
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                COUNT(DISTINCT specialty) as specialties_count
            FROM doctors
        """)
        stats = cursor.fetchone()
        
        # Médecins par spécialité
        cursor.execute("""
            SELECT 
                specialty,
                COUNT(*) as count
            FROM doctors
            GROUP BY specialty
            ORDER BY count DESC
        """)
        specialty_distribution = cursor.fetchall()
        
        # Performance des médecins
        cursor.execute("""
            SELECT 
                d.doctor_id,
                CONCAT(d.first_name, ' ', d.last_name) as doctor_name,
                d.specialty,
                COUNT(a.appointment_id) as total_appointments,
                SUM(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN a.status = 'cancelled' THEN 1 ELSE 0 END) as cancelled,
                ROUND(AVG(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END) * 100, 1) as completion_rate
            FROM doctors d
            LEFT JOIN appointments a ON d.doctor_id = a.doctor_id
            GROUP BY d.doctor_id
            ORDER BY total_appointments DESC
        """)
        performance = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            'stats': stats,
            'specialty_distribution': specialty_distribution,
            'performance': performance
        }
    
    # ============ ANALYSE DES DOSSIERS MÉDICAUX ============
    
    def analyze_medical_records(self):
        """Analyse des dossiers médicaux"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Statistiques générales
        cursor.execute("""
            SELECT 
                COUNT(*) as total_records,
                COUNT(DISTINCT patient_id) as unique_patients,
                COUNT(DISTINCT doctor_id) as unique_doctors
            FROM medicalrecords
        """)
        stats = cursor.fetchone()
        
        # Diagnostics les plus communs
        cursor.execute("""
            SELECT 
                diagnosis,
                COUNT(*) as frequency
            FROM medicalrecords
            GROUP BY diagnosis
            ORDER BY frequency DESC
            LIMIT 10
        """)
        common_diagnoses = cursor.fetchall()
        
        # Dossiers par médecin
        cursor.execute("""
            SELECT 
                CONCAT(d.first_name, ' ', d.last_name) as doctor_name,
                COUNT(mr.record_id) as records_count
            FROM doctors d
            LEFT JOIN medicalrecords mr ON d.doctor_id = mr.doctor_id
            GROUP BY d.doctor_id
            ORDER BY records_count DESC
        """)
        records_by_doctor = cursor.fetchall()
        
        # Dossiers par mois
        cursor.execute("""
            SELECT 
                DATE_FORMAT(record_date, '%Y-%m') as month,
                COUNT(*) as count
            FROM medicalrecords
            WHERE record_date >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
            GROUP BY DATE_FORMAT(record_date, '%Y-%m')
            ORDER BY month
        """)
        monthly_trend = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            'stats': stats,
            'common_diagnoses': common_diagnoses,
            'records_by_doctor': records_by_doctor,
            'monthly_trend': monthly_trend
        }
    
    # ============ ANALYSE DE SÉCURITÉ ============
    
    def analyze_security(self):
        """Analyse complète de la sécurité"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Statistiques des logs
        cursor.execute("""
            SELECT 
                COUNT(*) as total_logs,
                SUM(CASE WHEN action = 'LOGIN_SUCCESS' THEN 1 ELSE 0 END) as login_success,
                SUM(CASE WHEN action = 'LOGIN_FAILED' THEN 1 ELSE 0 END) as login_failed,
                SUM(CASE WHEN action = 'ACCOUNT_CREATED' THEN 1 ELSE 0 END) as account_created,
                SUM(CASE WHEN action = 'LOGOUT' THEN 1 ELSE 0 END) as logout
            FROM systemlogs
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        """)
        log_stats = cursor.fetchone()
        
        # Actions les plus fréquentes
        cursor.execute("""
            SELECT 
                action,
                COUNT(*) as count
            FROM systemlogs
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY action
            ORDER BY count DESC
            LIMIT 10
        """)
        frequent_actions = cursor.fetchall()
        
        # Connexions par heure
        cursor.execute("""
            SELECT 
                HOUR(timestamp) as hour,
                SUM(CASE WHEN action = 'LOGIN_SUCCESS' THEN 1 ELSE 0 END) as success,
                SUM(CASE WHEN action = 'LOGIN_FAILED' THEN 1 ELSE 0 END) as failed
            FROM systemlogs
            WHERE action IN ('LOGIN_SUCCESS', 'LOGIN_FAILED')
                AND timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY HOUR(timestamp)
            ORDER BY hour
        """)
        login_by_hour = cursor.fetchall()
        
        # IPs suspectes
        cursor.execute("""
            SELECT 
                ip_address,
                COUNT(*) as attempts,
                MAX(timestamp) as last_attempt,
                GROUP_CONCAT(DISTINCT action) as actions
            FROM systemlogs
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY ip_address
            HAVING COUNT(*) > 5 OR SUM(CASE WHEN action = 'LOGIN_FAILED' THEN 1 ELSE 0 END) > 3
            ORDER BY attempts DESC
        """)
        suspicious_ips = cursor.fetchall()
        
        # Alertes de sécurité
        cursor.execute("""
            SELECT 
                severity,
                alert_type,
                COUNT(*) as count,
                SUM(CASE WHEN is_resolved = 0 THEN 1 ELSE 0 END) as active
            FROM security_alerts
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            GROUP BY severity, alert_type
            ORDER BY 
                FIELD(severity, 'critical', 'high', 'medium', 'low'),
                count DESC
        """)
        alerts_summary = cursor.fetchall()
        
        # Règles IDS actives
        cursor.execute("""
            SELECT 
                rule_type,
                severity,
                COUNT(*) as count,
                SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active
            FROM ids_rules
            GROUP BY rule_type, severity
            ORDER BY rule_type
        """)
        ids_rules_summary = cursor.fetchall()
        
        # IPs bloquées
        cursor.execute("""
            SELECT 
                COUNT(*) as total_blocked,
                COUNT(DISTINCT ip_address) as unique_ips
            FROM blocked_ips
            WHERE expires_at IS NULL OR expires_at > NOW()
        """)
        blocked_stats = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        # Calcul du taux d'échec
        total_logins = (log_stats['login_success'] or 0) + (log_stats['login_failed'] or 0)
        failure_rate = (log_stats['login_failed'] / total_logins * 100) if total_logins > 0 else 0
        
        return {
            'log_stats': log_stats,
            'frequent_actions': frequent_actions,
            'login_by_hour': login_by_hour,
            'suspicious_ips': suspicious_ips,
            'alerts_summary': alerts_summary,
            'ids_rules_summary': ids_rules_summary,
            'blocked_stats': blocked_stats,
            'failure_rate': round(failure_rate, 2)
        }
    
    # ============ ANALYSE SYSTÈME ============
    
    def analyze_system_health(self):
        """Analyse de la santé système"""
        conn = self.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Dernière métrique
        cursor.execute("""
            SELECT 
                cpu_percent, ram_percent, disk_percent, status, timestamp
            FROM systemmetrics
            ORDER BY timestamp DESC
            LIMIT 1
        """)
        latest = cursor.fetchone()
        
        # Moyennes 24h
        cursor.execute("""
            SELECT 
                AVG(cpu_percent) as avg_cpu,
                AVG(ram_percent) as avg_ram,
                AVG(disk_percent) as avg_disk,
                MAX(cpu_percent) as max_cpu,
                MAX(ram_percent) as max_ram,
                COUNT(CASE WHEN status = 'critical' THEN 1 END) as critical_count,
                COUNT(CASE WHEN status = 'warning' THEN 1 END) as warning_count
            FROM systemmetrics
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """)
        daily_avg = cursor.fetchone()
        
        # Historique 7 jours
        cursor.execute("""
            SELECT 
                DATE(timestamp) as date,
                AVG(cpu_percent) as avg_cpu,
                AVG(ram_percent) as avg_ram,
                AVG(disk_percent) as avg_disk
            FROM systemmetrics
            WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY DATE(timestamp)
            ORDER BY date
        """)
        weekly_history = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Évaluation de l'état
        if latest:
            if latest['cpu_percent'] > 80 or latest['ram_percent'] > 80 or latest['disk_percent'] > 85:
                health_status = 'critical'
                health_message = 'Ressources système critiques'
            elif latest['cpu_percent'] > 60 or latest['ram_percent'] > 60 or latest['disk_percent'] > 75:
                health_status = 'warning'
                health_message = 'Utilisation élevée des ressources'
            else:
                health_status = 'healthy'
                health_message = 'Système en bonne santé'
        else:
            health_status = 'unknown'
            health_message = 'Données système non disponibles'
        
        return {
            'latest': latest,
            'daily_averages': daily_avg,
            'weekly_history': weekly_history,
            'health_status': health_status,
            'health_message': health_message
        }
    
    # ============ RAPPORT COMPLET ============
    
    def generate_full_report(self):
        """Génère un rapport d'analyse complet"""
        logger.info("Génération du rapport d'analyse complet...")
        
        report = {
            'generated_at': datetime.now().isoformat(),
            'appointments': self.analyze_appointments(),
            'appointments_prediction': self.predict_appointments(7),
            'patients': self.analyze_patients(),
            'doctors': self.analyze_doctors(),
            'medical_records': self.analyze_medical_records(),
            'security': self.analyze_security(),
            'system_health': self.analyze_system_health()
        }
        
        logger.info("Rapport d'analyse généré avec succès")
        return report
    
    # ============ MÉTRIQUES POUR DASHBOARD ============
    
    def get_dashboard_metrics(self):
        """Métriques simplifiées pour le dashboard"""
        try:
            appointments = self.analyze_appointments()
            patients = self.analyze_patients()
            doctors = self.analyze_doctors()
            security = self.analyze_security()
            prediction = self.predict_appointments(1)
            
            # Calcul des rendez-vous aujourd'hui
            today_str = datetime.now().date().isoformat()
            today_appointments = 0
            if appointments.get('daily_trend'):
                for d in appointments['daily_trend']:
                    if d.get('date') and str(d['date']) == today_str:
                        today_appointments = d.get('count', 0)
                        break
            
            return {
                'total_patients': patients.get('stats', {}).get('total') or 0,
                'new_patients_30d': patients.get('stats', {}).get('new_30d') or 0,
                'total_doctors': doctors.get('stats', {}).get('total') or 0,
                'specialties_count': doctors.get('stats', {}).get('specialties_count') or 0,
                'total_appointments': appointments.get('global', {}).get('total') or 0,
                'today_appointments': today_appointments,
                'scheduled': appointments.get('global', {}).get('scheduled') or 0,
                'completed': appointments.get('global', {}).get('completed') or 0,
                'cancelled': appointments.get('global', {}).get('cancelled') or 0,
                'failed_logins': security.get('log_stats', {}).get('login_failed') or 0,
                'success_logins': security.get('log_stats', {}).get('login_success') or 0,
                'suspicious_ips_count': len(security.get('suspicious_ips', [])),
                'predicted_tomorrow': prediction.get('predictions', [{}])[0].get('predicted_count', 0) if prediction.get('predictions') else 0,
                'trend_description': prediction.get('trend_description', 'données insuffisantes'),
                'failure_rate': security.get('failure_rate', 0)
            }
        except Exception as e:
            logger.error(f"Erreur dans get_dashboard_metrics: {e}")
            # Retourner des valeurs par défaut
            return {
                'total_patients': 0,
                'new_patients_30d': 0,
                'total_doctors': 0,
                'specialties_count': 0,
                'total_appointments': 0,
                'today_appointments': 0,
                'scheduled': 0,
                'completed': 0,
                'cancelled': 0,
                'failed_logins': 0,
                'success_logins': 0,
                'suspicious_ips_count': 0,
                'predicted_tomorrow': 0,
                'trend_description': 'erreur de chargement',
                'failure_rate': 0
            }