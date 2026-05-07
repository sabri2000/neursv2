# routes/admin_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from database.db import get_db_connection
from security.hash import hash_password
from datetime import datetime, timedelta
import mysql.connector

admin_bp = Blueprint('admin', __name__)

# =====================================================
# DASHBOARD PRINCIPAL ADMINISTRATEUR
# =====================================================

@admin_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard administrateur avec vue d'ensemble"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('auth.login'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Statistiques utilisateurs
    cursor.execute("SELECT COUNT(*) as total FROM Users")
    total_users = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Users WHERE role = 'patient'")
    total_patients = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Users WHERE role = 'doctor'")
    total_doctors = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Users WHERE role = 'admin'")
    total_admins = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Users WHERE is_active = FALSE")
    inactive_users = cursor.fetchone()['total']
    
    # Statistiques rendez-vous
    cursor.execute("SELECT COUNT(*) as total FROM Appointments")
    total_appointments = cursor.fetchone()['total']
    
    cursor.execute("""
        SELECT COUNT(*) as today FROM Appointments 
        WHERE DATE(appointment_date) = CURDATE()
    """)
    today_appointments = cursor.fetchone()['today']
    
    cursor.execute("""
        SELECT COUNT(*) as completed FROM Appointments 
        WHERE status = 'completed'
    """)
    completed_appointments = cursor.fetchone()['completed']
    
    # Statistiques sécurité
    cursor.execute("""
        SELECT COUNT(*) as failed_logins FROM SystemLogs 
        WHERE action = 'LOGIN_FAILED' AND DATE(timestamp) = CURDATE()
    """)
    failed_logins = cursor.fetchone()['failed_logins']
    
    cursor.execute("""
        SELECT COUNT(*) as blocked_ips FROM SystemLogs 
        WHERE action = 'BLOCKED_IP' AND DATE(timestamp) = CURDATE()
    """)
    blocked_ips = cursor.fetchone()['blocked_ips']
    
    # Dernières alertes de sécurité
    cursor.execute("""
        SELECT * FROM SystemLogs 
        WHERE action IN ('LOGIN_FAILED', 'BLOCKED_IP', 'ACCESS_DENIED')
        ORDER BY timestamp DESC
        LIMIT 10
    """)
    recent_alerts = cursor.fetchall()
    
    # Évolution des inscriptions (7 derniers jours)
    cursor.execute("""
        SELECT DATE(created_at) as date, COUNT(*) as count
        FROM Users
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY DATE(created_at)
        ORDER BY date ASC
    """)
    registration_stats = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_dashboard.html',
                         total_users=total_users,
                         total_patients=total_patients,
                         total_doctors=total_doctors,
                         total_admins=total_admins,
                         inactive_users=inactive_users,
                         total_appointments=total_appointments,
                         today_appointments=today_appointments,
                         completed_appointments=completed_appointments,
                         failed_logins=failed_logins,
                         blocked_ips=blocked_ips,
                         recent_alerts=recent_alerts,
                         registration_stats=registration_stats)


# =====================================================
# GESTION DES UTILISATEURS
# =====================================================

@admin_bp.route('/users')
@login_required
def users():
    """Liste de tous les utilisateurs"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer tous les utilisateurs avec leurs infos supplémentaires
    cursor.execute("""
        SELECT u.*, 
               CASE 
                   WHEN u.role = 'patient' THEN (SELECT CONCAT(first_name, ' ', last_name) FROM Patients WHERE user_id = u.user_id)
                   WHEN u.role = 'doctor' THEN (SELECT CONCAT(first_name, ' ', last_name) FROM Doctors WHERE user_id = u.user_id)
                   ELSE 'Administrateur'
               END as full_name
        FROM Users u
        ORDER BY u.created_at DESC
    """)
    users = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_users.html', users=users)


@admin_bp.route('/users/toggle-status/<int:user_id>', methods=['POST'])
@login_required
def toggle_user_status(user_id):
    """Activer/désactiver un utilisateur"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    # Empêcher l'admin de se désactiver lui-même
    if user_id == current_user.id:
        flash('Vous ne pouvez pas désactiver votre propre compte', 'danger')
        return redirect(url_for('admin.users'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.users'))
    
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            UPDATE Users SET is_active = NOT is_active 
            WHERE user_id = %s
        """, (user_id,))
        conn.commit()
        flash('Statut utilisateur modifié avec succès', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    """Supprimer un utilisateur"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    # Empêcher l'admin de se supprimer lui-même
    if user_id == current_user.id:
        flash('Vous ne pouvez pas supprimer votre propre compte', 'danger')
        return redirect(url_for('admin.users'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.users'))
    
    cursor = conn.cursor()
    
    try:
        # La suppression en cascade s'occupe des tables liées
        cursor.execute("DELETE FROM Users WHERE user_id = %s", (user_id,))
        conn.commit()
        flash('Utilisateur supprimé avec succès', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/change-role/<int:user_id>', methods=['POST'])
@login_required
def change_user_role(user_id):
    """Changer le rôle d'un utilisateur"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    new_role = request.form.get('role')
    if new_role not in ['patient', 'doctor', 'admin']:
        flash('Rôle invalide', 'danger')
        return redirect(url_for('admin.users'))
    
    # Empêcher de changer son propre rôle
    if user_id == current_user.id:
        flash('Vous ne pouvez pas modifier votre propre rôle', 'danger')
        return redirect(url_for('admin.users'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.users'))
    
    cursor = conn.cursor()
    
    try:
        cursor.execute("UPDATE Users SET role = %s WHERE user_id = %s", (new_role, user_id))
        conn.commit()
        flash('Rôle modifié avec succès', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.users'))


# =====================================================
# CRÉATION DE MÉDECIN
# =====================================================

@admin_bp.route('/doctors/create', methods=['GET', 'POST'])
@login_required
def create_doctor():
    """Créer un nouveau compte médecin"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    if request.method == 'GET':
        return render_template('admin_create_doctor.html')
    
    # POST : Création du médecin
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    specialty = request.form.get('specialty', '').strip()
    license_number = request.form.get('license_number', '').strip()
    phone = request.form.get('phone', '').strip()
    consultation_fee = request.form.get('consultation_fee', 0)
    
    # Validations
    if not all([email, password, first_name, last_name, specialty, license_number, phone]):
        flash('Tous les champs sont obligatoires', 'danger')
        return render_template('admin_create_doctor.html')
    
    if len(password) < 8:
        flash('Le mot de passe doit contenir au moins 8 caractères', 'danger')
        return render_template('admin_create_doctor.html')
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return render_template('admin_create_doctor.html')
    
    cursor = conn.cursor()
    
    try:
        # Vérifier si l'email existe déjà
        cursor.execute("SELECT user_id FROM Users WHERE email = %s", (email,))
        if cursor.fetchone():
            flash('Cet email est déjà utilisé', 'danger')
            return render_template('admin_create_doctor.html')
        
        # Hash du mot de passe
        hashed_password = hash_password(password)
        
        # Insertion dans Users
        cursor.execute("""
            INSERT INTO Users (email, password_hash, role, is_active)
            VALUES (%s, %s, 'doctor', TRUE)
        """, (email, hashed_password))
        user_id = cursor.lastrowid
        
        # Insertion dans Doctors
        cursor.execute("""
            INSERT INTO Doctors (user_id, first_name, last_name, specialty, license_number, phone, consultation_fee)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (user_id, first_name, last_name, specialty, license_number, phone, consultation_fee))
        
        conn.commit()
        flash(f'Médecin {first_name} {last_name} créé avec succès !', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.users'))


# =====================================================
# LOGS DE SÉCURITÉ
# =====================================================

@admin_bp.route('/security/logs')
@login_required
def security_logs():
    """Consultation des logs de sécurité"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Paramètres de filtrage
    action_filter = request.args.get('action', '')
    date_filter = request.args.get('date', '')
    ip_filter = request.args.get('ip', '')
    
    # Construction de la requête
    query = """
        SELECT l.*, u.email as user_email
        FROM SystemLogs l
        LEFT JOIN Users u ON l.user_id = u.user_id
        WHERE 1=1
    """
    params = []
    
    if action_filter:
        query += " AND l.action = %s"
        params.append(action_filter)
    
    if date_filter:
        query += " AND DATE(l.timestamp) = %s"
        params.append(date_filter)
    
    if ip_filter:
        query += " AND l.ip_address LIKE %s"
        params.append(f"%{ip_filter}%")
    
    query += " ORDER BY l.timestamp DESC LIMIT 500"
    
    cursor.execute(query, params)
    logs = cursor.fetchall()
    
    # Récupérer les types d'actions pour le filtre
    cursor.execute("SELECT DISTINCT action FROM SystemLogs ORDER BY action")
    actions = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_security_logs.html',
                         logs=logs,
                         actions=actions,
                         action_filter=action_filter,
                         date_filter=date_filter,
                         ip_filter=ip_filter)


# =====================================================
# STATISTIQUES AVANCÉES
# =====================================================

@admin_bp.route('/statistics')
@login_required
def statistics():
    """Statistiques détaillées du système"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Rendez-vous par mois (12 derniers mois)
    cursor.execute("""
        SELECT DATE_FORMAT(appointment_date, '%Y-%m') as month, 
               COUNT(*) as count,
               SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed
        FROM Appointments
        WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
        GROUP BY DATE_FORMAT(appointment_date, '%Y-%m')
        ORDER BY month ASC
    """)
    appointments_by_month = cursor.fetchall()
    
    # Top 5 médecins les plus consultés
    cursor.execute("""
        SELECT d.first_name, d.last_name, d.specialty, COUNT(*) as consultation_count
        FROM Appointments a
        JOIN Doctors d ON a.doctor_id = d.doctor_id
        GROUP BY d.doctor_id
        ORDER BY consultation_count DESC
        LIMIT 5
    """)
    top_doctors = cursor.fetchall()
    
    # Activité par heure
    cursor.execute("""
        SELECT HOUR(appointment_date) as hour, COUNT(*) as count
        FROM Appointments
        GROUP BY HOUR(appointment_date)
        ORDER BY hour ASC
    """)
    activity_by_hour = cursor.fetchall()
    
    # Logs par type d'action
    cursor.execute("""
        SELECT action, COUNT(*) as count
        FROM SystemLogs
        WHERE timestamp >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY action
        ORDER BY count DESC
    """)
    logs_by_action = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_statistics.html',
                         appointments_by_month=appointments_by_month,
                         top_doctors=top_doctors,
                         activity_by_hour=activity_by_hour,
                         logs_by_action=logs_by_action)


# =====================================================
# ALERTES DE SÉCURITÉ (API)
# =====================================================

@admin_bp.route('/api/alerts')
@login_required
def get_alerts():
    """API pour récupérer les alertes récentes (AJAX)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Non autorisé'}), 403
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Erreur technique'}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT l.*, u.email as user_email
        FROM SystemLogs l
        LEFT JOIN Users u ON l.user_id = u.user_id
        WHERE l.action IN ('LOGIN_FAILED', 'BLOCKED_IP', 'ACCESS_DENIED')
        AND l.timestamp >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        ORDER BY l.timestamp DESC
        LIMIT 50
    """)
    alerts = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return jsonify({'alerts': alerts})


# =====================================================
# NETTOYAGE DES LOGS (Maintenance)
# =====================================================

@admin_bp.route('/maintenance/clean-logs', methods=['POST'])
@login_required
def clean_logs():
    """Nettoyer les logs de plus de 30 jours"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            DELETE FROM SystemLogs 
            WHERE timestamp < DATE_SUB(NOW(), INTERVAL 30 DAY)
        """)
        deleted_count = cursor.rowcount
        conn.commit()
        flash(f'{deleted_count} logs supprimés avec succès', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.security_logs'))
# =====================================================
# MONITORING SYSTÈME
# =====================================================

@admin_bp.route('/monitoring')
@login_required
def monitoring():
    """Dashboard de monitoring système"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    from monitoring.system_monitor import SystemMonitor
    
    # Dernière métrique
    latest = SystemMonitor.get_latest_metric()
    
    # Statistiques
    stats = SystemMonitor.get_statistics()
    
    # Historique (dernières 24h)
    history = SystemMonitor.get_recent_metrics(24)
    
    # Informations système
    system_info = SystemMonitor.get_system_info()
    
    return render_template('admin_monitoring.html',
                         latest=latest,
                         stats=stats,
                         history=history,
                         system_info=system_info)


@admin_bp.route('/monitoring/refresh')
@login_required
def refresh_monitoring():
    """Force la collecte et retourne les métriques en JSON"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Non autorisé'}), 403
    
    from monitoring.system_monitor import SystemMonitor
    
    # Collecter et sauvegarder
    metrics = SystemMonitor.collect_metrics()
    SystemMonitor.save_metrics(metrics)
    
    return jsonify({
        'success': True,
        'metrics': metrics
    })


@admin_bp.route('/monitoring/history')
@login_required
def monitoring_history():
    """API pour l'historique des métriques"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Non autorisé'}), 403
    
    from monitoring.system_monitor import SystemMonitor
    
    hours = request.args.get('hours', 24, type=int)
    metrics = SystemMonitor.get_recent_metrics(hours)
    
    return jsonify({
        'metrics': metrics
    })
# =====================================================
# SÉCURITÉ AVANCÉE - IDS & WAF
# =====================================================

@admin_bp.route('/security/dashboard')
@login_required
def security_dashboard():
    """Dashboard de sécurité avancée"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Statistiques des alertes
    cursor.execute("""
        SELECT severity, COUNT(*) as count 
        FROM Security_Alerts 
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY severity
    """)
    alert_stats = cursor.fetchall()
    
    # IPs bloquées
    cursor.execute("""
        SELECT * FROM Blocked_IPs 
        WHERE expires_at IS NULL OR expires_at > NOW()
        ORDER BY blocked_at DESC
        LIMIT 20
    """)
    blocked_ips = cursor.fetchall()
    
    # Règles IDS actives
    cursor.execute("SELECT * FROM IDS_Rules WHERE is_active = 1")
    active_rules = cursor.fetchall()
    
    # Alertes récentes
    cursor.execute("""
        SELECT * FROM Security_Alerts 
        ORDER BY created_at DESC 
        LIMIT 50
    """)
    recent_alerts = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_security_dashboard.html',
                         alert_stats=alert_stats,
                         blocked_ips=blocked_ips,
                         active_rules=active_rules,
                         recent_alerts=recent_alerts)


@admin_bp.route('/security/unblock-ip/<int:ip_id>', methods=['POST'])
@login_required
def unblock_ip(ip_id):
    """Débloquer une IP"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("DELETE FROM Blocked_IPs WHERE ip_id = %s", (ip_id,))
        conn.commit()
        flash('IP débloquée avec succès', 'success')
    except Exception as e:
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.security_dashboard'))


@admin_bp.route('/security/add-rule', methods=['POST'])
@login_required
def add_ids_rule():
    """Ajouter une règle IDS personnalisée"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Non autorisé'}), 403
    
    rule_name = request.form.get('rule_name')
    rule_pattern = request.form.get('rule_pattern')
    rule_type = request.form.get('rule_type')
    severity = request.form.get('severity')
    action = request.form.get('action')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO IDS_Rules (rule_name, rule_pattern, rule_type, severity, action)
            VALUES (%s, %s, %s, %s, %s)
        """, (rule_name, rule_pattern, rule_type, severity, action))
        conn.commit()
        flash('Règle ajoutée avec succès', 'success')
    except Exception as e:
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin.security_dashboard'))