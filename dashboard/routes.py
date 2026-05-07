# dashboard/routes.py
from flask import render_template, jsonify, request
from flask_login import login_required, current_user
from dashboard import dashboard_bp
from dashboard.data import (
    get_overview_stats, get_appointments_data, get_patients_data,
    get_doctors_data, get_medical_records_data, get_security_data,
    get_db_connection
)
from datetime import datetime

@dashboard_bp.route('/dashboard')
@login_required
def admin_dashboard():
    section = request.args.get('section', 'overview')

    overview = get_overview_stats()

    appts = pats = docs = records = security = None
    if section == 'appointments':
        appts = get_appointments_data()
    elif section == 'patients':
        pats = get_patients_data()
    elif section == 'doctors':
        docs = get_doctors_data()
    elif section == 'records':
        records = get_medical_records_data()
    elif section == 'security':
        security = get_security_data()

    return render_template(
        'admin_dashboard.html',
        section=section,
        overview=overview,
        appointments=appts,
        patients=pats,
        doctors=docs,
        records=records,
        security=security,
        current_user=current_user
    )

@dashboard_bp.route('/api/dashboard/realtime')
@login_required
def api_realtime():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS c FROM appointments WHERE DATE(appointment_date)=CURDATE()")
    today = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM systemlogs WHERE action='LOGIN_FAILED' AND timestamp >= DATE_SUB(NOW(),INTERVAL 1 HOUR)")
    failed = cur.fetchone()['c']
    cur.execute("SELECT cpu_percent, ram_percent, disk_percent FROM systemmetrics ORDER BY timestamp DESC LIMIT 1")
    metrics = cur.fetchone() or {'cpu_percent': 0, 'ram_percent': 0, 'disk_percent': 0}
    cur.close()
    conn.close()
    return jsonify(dict(
        today_appts=today,
        failed_logins_1h=failed,
        cpu=round(metrics['cpu_percent'], 1),
        ram=round(metrics['ram_percent'], 1),
        disk=round(metrics['disk_percent'], 1),
        timestamp=datetime.now().strftime('%H:%M:%S')
    ))

@dashboard_bp.route('/api/block-ip', methods=['POST'])
@login_required
def block_ip():
    ip = request.json.get('ip')
    if not ip:
        return jsonify({'error': 'IP manquante'}), 400
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT IGNORE INTO blocked_ips (ip_address, reason)
            VALUES (%s, 'Blocked via admin dashboard')
        """, (ip,))
        conn.commit()
        return jsonify({'success': True, 'message': f'IP {ip} bloquée'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
        conn.close()