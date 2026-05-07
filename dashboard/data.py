# dashboard/data.py
import mysql.connector
from datetime import datetime, timedelta
from dashboard.charts import make_line_chart, make_pie_chart, make_bar_chart

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="neurosecure_db"
    )

# ---------- OVERVIEW ----------
def get_overview_stats():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS c FROM users")
    total_users = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM patients")
    total_patients = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM doctors")
    total_doctors = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM appointments")
    total_appointments = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM appointments WHERE DATE(appointment_date)=CURDATE()")
    today_appointments = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM patients WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)")
    new_patients = cur.fetchone()['c']

    # appointments per day last 30d
    cur.execute("""
        SELECT DATE(appointment_date) AS d, COUNT(*) AS cnt
        FROM appointments
        WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY d ORDER BY d
    """)
    appt_per_day = cur.fetchall()

    # status distribution
    cur.execute("""
        SELECT status, COUNT(*) AS cnt FROM appointments GROUP BY status
    """)
    appt_status = cur.fetchall()

    # roles distribution
    cur.execute("SELECT role, COUNT(*) AS cnt FROM users GROUP BY role")
    user_roles = cur.fetchall()

    cur.close(); conn.close()

    chart_appt_day = make_line_chart(
        [str(r['d']) for r in appt_per_day],
        [r['cnt'] for r in appt_per_day],
        'Rendez-vous par jour (30 derniers jours)', '#3b82f6'
    ) if appt_per_day else ''

    chart_appt_status = make_pie_chart(
        [r['status'] for r in appt_status],
        [r['cnt'] for r in appt_status],
        'Distribution des statuts'
    ) if appt_status else ''

    chart_user_roles = make_pie_chart(
        [r['role'] for r in user_roles],
        [r['cnt'] for r in user_roles],
        'Distribution des rôles utilisateurs'
    ) if user_roles else ''

    return dict(
        total_users=total_users,
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=total_appointments,
        today_appointments=today_appointments,
        new_patients_30d=new_patients,
        charts=dict(
            appt_day=chart_appt_day,
            appt_status=chart_appt_status,
            user_roles=chart_user_roles
        )
    )

# ---------- APPOINTMENTS ----------
def get_appointments_data():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT a.appointment_id, a.appointment_date, a.status, a.reason,
               CONCAT(p.first_name,' ',p.last_name) AS patient_name,
               CONCAT(d.first_name,' ',d.last_name) AS doctor_name,
               d.specialty
        FROM appointments a
        JOIN patients p ON a.patient_id=p.patient_id
        JOIN doctors d ON a.doctor_id=d.doctor_id
        ORDER BY a.appointment_date DESC LIMIT 100
    """)
    table = cur.fetchall()

    cur.execute("""
        SELECT DATE(appointment_date) AS d, COUNT(*) AS cnt
        FROM appointments
        WHERE appointment_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY d ORDER BY d
    """)
    over_time = cur.fetchall()

    cur.execute("""
        SELECT CONCAT(d.first_name,' ',d.last_name) AS doctor,
               COUNT(a.appointment_id) AS cnt
        FROM doctors d LEFT JOIN appointments a ON d.doctor_id=a.doctor_id
        GROUP BY d.doctor_id ORDER BY cnt DESC LIMIT 10
    """)
    workload = cur.fetchall()

    cur.execute("SELECT status, COUNT(*) AS cnt FROM appointments GROUP BY status")
    status_dist = cur.fetchall()

    cur.close(); conn.close()

    chart_over_time = make_line_chart(
        [str(r['d']) for r in over_time],
        [r['cnt'] for r in over_time],
        'Rendez-vous dans le temps', '#3b82f6'
    ) if over_time else ''

    chart_workload = make_bar_chart(
        [r['doctor'] for r in workload],
        [r['cnt'] for r in workload],
        'Charge de travail par médecin', '#10b981'
    ) if workload else ''

    chart_status = make_pie_chart(
        [r['status'] for r in status_dist],
        [r['cnt'] for r in status_dist],
        'Répartition des statuts'
    ) if status_dist else ''

    return dict(
        table=table,
        charts=dict(
            over_time=chart_over_time,
            workload=chart_workload,
            status=chart_status
        )
    )

# ---------- PATIENTS ----------
def get_patients_data():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT p.patient_id, p.first_name, p.last_name, p.date_of_birth,
               p.phone, p.blood_type, p.created_at, u.email
        FROM patients p JOIN users u ON p.user_id=u.user_id
        ORDER BY p.created_at DESC
    """)
    table = cur.fetchall()

    # age distribution buckets
    cur.execute("""
        SELECT
          SUM(CASE WHEN TIMESTAMPDIFF(YEAR,date_of_birth,CURDATE()) < 18 THEN 1 ELSE 0 END) AS u18,
          SUM(CASE WHEN TIMESTAMPDIFF(YEAR,date_of_birth,CURDATE()) BETWEEN 18 AND 35 THEN 1 ELSE 0 END) AS a18_35,
          SUM(CASE WHEN TIMESTAMPDIFF(YEAR,date_of_birth,CURDATE()) BETWEEN 36 AND 60 THEN 1 ELSE 0 END) AS a36_60,
          SUM(CASE WHEN TIMESTAMPDIFF(YEAR,date_of_birth,CURDATE()) > 60 THEN 1 ELSE 0 END) AS over60
        FROM patients
    """)
    age = cur.fetchone()

    cur.execute("""
        SELECT blood_type, COUNT(*) AS cnt FROM patients
        WHERE blood_type IS NOT NULL GROUP BY blood_type
    """)
    blood = cur.fetchall()

    cur.execute("""
        SELECT DATE(created_at) AS d, COUNT(*) AS cnt FROM patients
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY d ORDER BY d
    """)
    trend = cur.fetchall()

    cur.close(); conn.close()

    age_labels = ['< 18 ans', '18-35 ans', '36-60 ans', '> 60 ans']
    age_values = [age['u18'] or 0, age['a18_35'] or 0,
                  age['a36_60'] or 0, age['over60'] or 0]
    chart_age = make_pie_chart(age_labels, age_values, 'Distribution par âge')

    chart_blood = make_bar_chart(
        [r['blood_type'] for r in blood],
        [r['cnt'] for r in blood],
        'Distribution des groupes sanguins', '#ef4444'
    ) if blood else ''

    chart_trend = make_line_chart(
        [str(r['d']) for r in trend],
        [r['cnt'] for r in trend],
        'Inscriptions patients (30 jours)', '#8b5cf6'
    ) if trend else ''

    return dict(table=table, charts=dict(age=chart_age, blood=chart_blood, trend=chart_trend))

# ---------- DOCTORS ----------
def get_doctors_data():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT d.doctor_id, d.first_name, d.last_name, d.specialty,
               d.license_number, d.phone, d.consultation_fee,
               u.email,
               COUNT(a.appointment_id) AS appointment_count
        FROM doctors d
        JOIN users u ON d.user_id=u.user_id
        LEFT JOIN appointments a ON d.doctor_id=a.doctor_id
        GROUP BY d.doctor_id ORDER BY appointment_count DESC
    """)
    table = cur.fetchall()

    cur.execute("""
        SELECT specialty, COUNT(*) AS cnt FROM doctors GROUP BY specialty ORDER BY cnt DESC
    """)
    by_specialty = cur.fetchall()

    cur.execute("""
        SELECT CONCAT(d.first_name,' ',d.last_name) AS doctor,
               COUNT(a.appointment_id) AS cnt
        FROM doctors d LEFT JOIN appointments a ON d.doctor_id=a.doctor_id
        GROUP BY d.doctor_id ORDER BY cnt DESC LIMIT 10
    """)
    appt_per_doc = cur.fetchall()

    cur.close(); conn.close()

    chart_specialty = make_pie_chart(
        [r['specialty'] for r in by_specialty],
        [r['cnt'] for r in by_specialty],
        'Médecins par spécialité'
    ) if by_specialty else ''

    chart_appt = make_bar_chart(
        [r['doctor'] for r in appt_per_doc],
        [r['cnt'] for r in appt_per_doc],
        'Rendez-vous par médecin', '#10b981'
    ) if appt_per_doc else ''

    return dict(table=table, charts=dict(specialty=chart_specialty, appt=chart_appt))

# ---------- MEDICAL RECORDS ----------
def get_medical_records_data():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT mr.record_id, mr.diagnosis, mr.prescription, mr.record_date,
               CONCAT(p.first_name,' ',p.last_name) AS patient_name,
               CONCAT(d.first_name,' ',d.last_name) AS doctor_name,
               d.specialty
        FROM medicalrecords mr
        JOIN patients p ON mr.patient_id=p.patient_id
        JOIN doctors d ON mr.doctor_id=d.doctor_id
        ORDER BY mr.record_date DESC LIMIT 100
    """)
    table = cur.fetchall()

    cur.execute("""
        SELECT diagnosis, COUNT(*) AS cnt FROM medicalrecords
        GROUP BY diagnosis ORDER BY cnt DESC LIMIT 10
    """)
    diag = cur.fetchall()

    cur.execute("""
        SELECT CONCAT(d.first_name,' ',d.last_name) AS doctor, COUNT(*) AS cnt
        FROM medicalrecords mr JOIN doctors d ON mr.doctor_id=d.doctor_id
        GROUP BY mr.doctor_id ORDER BY cnt DESC
    """)
    per_doc = cur.fetchall()

    cur.close(); conn.close()

    chart_diag = make_bar_chart(
        [r['diagnosis'][:25] for r in diag],
        [r['cnt'] for r in diag],
        'Diagnostics les plus fréquents', '#f59e0b', horizontal=True
    ) if diag else ''

    chart_doc = make_bar_chart(
        [r['doctor'] for r in per_doc],
        [r['cnt'] for r in per_doc],
        'Dossiers par médecin', '#6366f1'
    ) if per_doc else ''

    return dict(table=table, charts=dict(diagnoses=chart_diag, per_doctor=chart_doc))

# ---------- SECURITY ----------
def get_security_data():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    # logs stats
    cur.execute("""
        SELECT action, COUNT(*) AS cnt FROM systemlogs GROUP BY action ORDER BY cnt DESC
    """)
    log_actions = cur.fetchall()

    cur.execute("""
        SELECT
          SUM(CASE WHEN action='LOGIN_SUCCESS' THEN 1 ELSE 0 END) AS success,
          SUM(CASE WHEN action='LOGIN_FAILED' THEN 1 ELSE 0 END) AS failed
        FROM systemlogs
    """)
    login_stats = cur.fetchone()

    # recent logs
    cur.execute("""
        SELECT l.log_id, l.action, l.ip_address, l.details, l.timestamp, u.email
        FROM systemlogs l LEFT JOIN users u ON l.user_id=u.user_id
        ORDER BY l.timestamp DESC LIMIT 50
    """)
    logs_table = cur.fetchall()

    # security alerts
    cur.execute("""
        SELECT alert_type, severity, COUNT(*) AS cnt, MAX(created_at) AS last_seen
        FROM security_alerts GROUP BY alert_type, severity ORDER BY cnt DESC
    """)
    alerts = cur.fetchall()

    cur.execute("""
        SELECT severity, COUNT(*) AS cnt FROM security_alerts GROUP BY severity
    """)
    alert_severity = cur.fetchall()

    # blocked IPs
    cur.execute("SELECT ip_address, reason, blocked_at, expires_at FROM blocked_ips")
    blocked_ips = cur.fetchall()

    # IDS rules
    cur.execute("""
        SELECT rule_name, rule_type, severity, action, is_active FROM ids_rules ORDER BY rule_id
    """)
    ids_rules = cur.fetchall()

    cur.execute("""
        SELECT rule_type, COUNT(*) AS cnt FROM ids_rules GROUP BY rule_type
    """)
    ids_types = cur.fetchall()

    cur.execute("""
        SELECT
          SUM(CASE WHEN is_active=1 THEN 1 ELSE 0 END) AS active,
          SUM(CASE WHEN is_active=0 THEN 1 ELSE 0 END) AS inactive
        FROM ids_rules
    """)
    ids_status = cur.fetchone()

    # suspicious IPs (>3 failed logins)
    cur.execute("""
        SELECT ip_address, COUNT(*) AS attempts, MAX(timestamp) AS last_attempt
        FROM systemlogs WHERE action='LOGIN_FAILED'
        GROUP BY ip_address HAVING attempts > 3 ORDER BY attempts DESC
    """)
    suspicious = cur.fetchall()

    cur.close(); conn.close()

    # Charts
    chart_login = make_bar_chart(
        ['Connexions réussies', 'Tentatives échouées'],
        [login_stats['success'] or 0, login_stats['failed'] or 0],
        'Succès vs Échecs de connexion',
        '#3b82f6'
    )

    chart_actions = make_bar_chart(
        [r['action'][:20] for r in log_actions[:8]],
        [r['cnt'] for r in log_actions[:8]],
        'Actions les plus fréquentes', '#f59e0b', horizontal=True
    ) if log_actions else ''

    chart_alert_sev = make_pie_chart(
        [r['severity'] for r in alert_severity],
        [r['cnt'] for r in alert_severity],
        'Alertes par sévérité'
    ) if alert_severity else ''

    chart_ids_types = make_pie_chart(
        [r['rule_type'] for r in ids_types],
        [r['cnt'] for r in ids_types],
        'Types de règles IDS'
    ) if ids_types else ''

    chart_ids_status = make_pie_chart(
        ['Actives', 'Inactives'],
        [ids_status['active'] or 0, ids_status['inactive'] or 0],
        'Statut des règles IDS'
    )

    return dict(
        login_stats=login_stats,
        logs_table=logs_table,
        alerts=alerts,
        blocked_ips=blocked_ips,
        ids_rules=ids_rules,
        suspicious=suspicious,
        charts=dict(
            login=chart_login,
            actions=chart_actions,
            alert_severity=chart_alert_sev,
            ids_types=chart_ids_types,
            ids_status=chart_ids_status
        )
    )