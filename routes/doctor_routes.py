# routes/doctor_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from database.db import get_db_connection
from datetime import datetime
import mysql.connector
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify

doctor_bp = Blueprint('doctor', __name__)


# =====================================================
# DASHBOARD PRINCIPAL MÉDECIN
# =====================================================

@doctor_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard médecin avec vue d'ensemble"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('auth.login'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.login'))
    
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone, p.date_of_birth
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.doctor_id = %s AND DATE(a.appointment_date) = CURDATE()
        ORDER BY a.appointment_date ASC
    """, (doctor['doctor_id'],))
    today_appointments = cursor.fetchall()
    
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.doctor_id = %s AND DATE(a.appointment_date) > CURDATE() AND a.status = 'scheduled'
        ORDER BY a.appointment_date ASC
        LIMIT 10
    """, (doctor['doctor_id'],))
    upcoming_appointments = cursor.fetchall()
    
    cursor.execute("SELECT COUNT(DISTINCT patient_id) as total_patients FROM appointments WHERE doctor_id = %s", (doctor['doctor_id'],))
    total_patients = cursor.fetchone()['total_patients'] or 0
    
    cursor.execute("SELECT COUNT(*) as total_appointments FROM appointments WHERE doctor_id = %s", (doctor['doctor_id'],))
    total_appointments = cursor.fetchone()['total_appointments'] or 0
    
    cursor.execute("""
        SELECT COUNT(*) as completed_today FROM appointments 
        WHERE doctor_id = %s AND DATE(appointment_date) = CURDATE() AND status = 'completed'
    """, (doctor['doctor_id'],))
    completed_today = cursor.fetchone()['completed_today'] or 0
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_dashboard.html',
                         doctor=doctor,
                         today_appointments=today_appointments,
                         upcoming_appointments=upcoming_appointments,
                         total_patients=total_patients,
                         total_appointments=total_appointments,
                         completed_today=completed_today)


# =====================================================
# LISTE DES PATIENTS
# =====================================================

@doctor_bp.route('/patients')
@login_required
def patients():
    """Liste de tous les patients du médecin"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT DISTINCT p.*, 
               (SELECT MAX(appointment_date) FROM appointments a2 
                WHERE a2.patient_id = p.patient_id AND a2.doctor_id = %s) as last_visit,
               (SELECT COUNT(*) FROM appointments a3 
                WHERE a3.patient_id = p.patient_id AND a3.doctor_id = %s) as total_visits
        FROM patients p
        JOIN appointments a ON p.patient_id = a.patient_id
        WHERE a.doctor_id = %s
        ORDER BY p.last_name ASC
    """, (doctor['doctor_id'], doctor['doctor_id'], doctor['doctor_id']))
    patients = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_patients.html',
                         patients=patients,
                         doctor=doctor)
# =====================================================
# RECHERCHE RAPIDE PATIENTS (AJOUT NOUVEAU)
# =====================================================

@doctor_bp.route('/patients/search')
@login_required
def search_patients():
    """Recherche rapide de patients (API AJAX)"""
    if current_user.role != 'doctor':
        return jsonify({'error': 'Non autorisé'}), 403
    
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([])
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Erreur technique'}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        cursor.close()
        conn.close()
        return jsonify([])
    
    search_term = f"%{query}%"
    cursor.execute("""
        SELECT DISTINCT p.patient_id, p.first_name, p.last_name, p.phone, p.date_of_birth,
               (SELECT MAX(appointment_date) FROM appointments WHERE patient_id = p.patient_id AND doctor_id = %s) as last_visit
        FROM patients p
        JOIN appointments a ON p.patient_id = a.patient_id
        WHERE a.doctor_id = %s AND (p.first_name LIKE %s OR p.last_name LIKE %s OR p.phone LIKE %s)
        LIMIT 20
    """, (doctor['doctor_id'], doctor['doctor_id'], search_term, search_term, search_term))
    
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return jsonify(results)


# =====================================================
# MES RENDEZ-VOUS
# =====================================================

@doctor_bp.route('/appointments')
@login_required
def appointments():
    """Gestion des rendez-vous du médecin"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone, p.date_of_birth
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.doctor_id = %s
        ORDER BY a.appointment_date DESC
    """, (doctor['doctor_id'],))
    appointments = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_appointments.html',
                         appointments=appointments,
                         doctor=doctor)


# =====================================================
# COMPLÉTER UN RENDEZ-VOUS AVEC DIAGNOSTIC
# =====================================================

@doctor_bp.route('/appointments/complete/<int:appointment_id>', methods=['POST'])
@login_required
def complete_appointment(appointment_id):
    """Marquer un rendez-vous comme complété et créer un dossier médical"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    # Récupérer les données du formulaire
    diagnosis = request.form.get('diagnosis', '').strip()
    prescription = request.form.get('prescription', '').strip()
    notes = request.form.get('notes', '').strip()
    
    if not diagnosis:
        flash('Le diagnostic est obligatoire', 'danger')
        return redirect(url_for('doctor.appointments'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.appointments'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.appointments'))
    
    try:
        cursor.execute("""
            SELECT appointment_id, status, patient_id, doctor_id FROM appointments 
            WHERE appointment_id = %s AND doctor_id = %s
        """, (appointment_id, doctor['doctor_id']))
        appointment = cursor.fetchone()
        
        if not appointment:
            flash('Rendez-vous non trouvé', 'danger')
            return redirect(url_for('doctor.appointments'))
        
        if appointment['status'] == 'completed':
            flash('Ce rendez-vous est déjà complété', 'warning')
            return redirect(url_for('doctor.appointments'))
        
        # Mettre à jour le statut du rendez-vous
        cursor.execute("UPDATE appointments SET status = 'completed', updated_at = NOW() WHERE appointment_id = %s", (appointment_id,))
        
        # Créer le dossier médical
        cursor.execute("""
            INSERT INTO medicalrecords (patient_id, doctor_id, diagnosis, prescription, notes, record_date, created_at)
            VALUES (%s, %s, %s, %s, %s, CURDATE(), NOW())
        """, (appointment['patient_id'], doctor['doctor_id'], diagnosis, prescription, notes))
        
        conn.commit()
        
        # Logger l'action
        cursor.execute("""
            INSERT INTO systemlogs (user_id, action, ip_address, details, timestamp)
            VALUES (%s, 'APPOINTMENT_COMPLETED', %s, %s, NOW())
        """, (current_user.id, request.remote_addr, f"RDV {appointment_id} complété avec diagnostic: {diagnosis[:50]}"))
        conn.commit()
        
        flash('Rendez-vous complété et dossier médical enregistré avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('doctor.appointments'))


# =====================================================
# CONSULTATION DÉTAILLÉE D'UN PATIENT
# =====================================================

@doctor_bp.route('/patient/<int:patient_id>')
@login_required
def view_patient(patient_id):
    """Voir les détails complets d'un patient"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.patients'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT COUNT(*) as has_consulted FROM appointments 
        WHERE patient_id = %s AND doctor_id = %s
    """, (patient_id, doctor['doctor_id']))
    has_consulted = cursor.fetchone()['has_consulted']
    
    if has_consulted == 0:
        flash('Vous n\'avez pas accès à ce patient', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT p.*, u.email, u.created_at as registered_at
        FROM patients p
        JOIN users u ON p.user_id = u.user_id
        WHERE p.patient_id = %s
    """, (patient_id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT * FROM appointments 
        WHERE patient_id = %s AND doctor_id = %s
        ORDER BY appointment_date DESC
    """, (patient_id, doctor['doctor_id']))
    appointments = cursor.fetchall()
    
    cursor.execute("""
        SELECT * FROM medicalrecords 
        WHERE patient_id = %s AND doctor_id = %s
        ORDER BY record_date DESC
    """, (patient_id, doctor['doctor_id']))
    medical_records = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_view_patient.html',
                         patient=patient,
                         doctor=doctor,
                         appointments=appointments,
                         medical_records=medical_records)


# =====================================================
# AJOUTER UN DIAGNOSTIC
# =====================================================

@doctor_bp.route('/patient/<int:patient_id>/add-diagnosis', methods=['GET', 'POST'])
@login_required
def add_diagnosis(patient_id):
    """Ajouter un diagnostic pour un patient"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.patients'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT COUNT(*) as has_consulted FROM appointments 
        WHERE patient_id = %s AND doctor_id = %s
    """, (patient_id, doctor['doctor_id']))
    has_consulted = cursor.fetchone()['has_consulted']
    
    if has_consulted == 0:
        flash('Vous n\'avez pas accès à ce patient', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("SELECT first_name, last_name FROM patients WHERE patient_id = %s", (patient_id,))
    patient = cursor.fetchone()
    
    if request.method == 'GET':
        cursor.close()
        conn.close()
        return render_template('doctor_add_diagnosis.html',
                             patient=patient,
                             patient_id=patient_id,
                             doctor=doctor)
    
    diagnosis = request.form.get('diagnosis', '').strip()
    prescription = request.form.get('prescription', '').strip()
    notes = request.form.get('notes', '').strip()
    record_date = request.form.get('record_date', datetime.now().strftime('%Y-%m-%d'))
    
    if not diagnosis:
        flash('Le diagnostic est obligatoire', 'danger')
        cursor.close()
        conn.close()
        return render_template('doctor_add_diagnosis.html',
                             patient=patient,
                             patient_id=patient_id,
                             doctor=doctor)
    
    try:
        cursor.execute("""
            INSERT INTO medicalrecords (patient_id, doctor_id, diagnosis, prescription, notes, record_date, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
        """, (patient_id, doctor['doctor_id'], diagnosis, prescription, notes, record_date))
        conn.commit()
        flash('Diagnostic ajouté avec succès !', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('doctor.view_patient', patient_id=patient_id))


# =====================================================
# MODIFIER UN DIAGNOSTIC
# =====================================================

@doctor_bp.route('/diagnosis/edit/<int:record_id>', methods=['GET', 'POST'])
@login_required
def edit_diagnosis(record_id):
    """Modifier un diagnostic existant"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT mr.*, p.first_name, p.last_name
        FROM medicalrecords mr
        JOIN patients p ON mr.patient_id = p.patient_id
        WHERE mr.record_id = %s AND mr.doctor_id = %s
    """, (record_id, doctor['doctor_id']))
    record = cursor.fetchone()
    
    if not record:
        flash('Diagnostic non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    if request.method == 'GET':
        cursor.close()
        conn.close()
        return render_template('doctor_edit_diagnosis.html', record=record, doctor=doctor)
    
    diagnosis = request.form.get('diagnosis', '').strip()
    prescription = request.form.get('prescription', '').strip()
    notes = request.form.get('notes', '').strip()
    
    if not diagnosis:
        flash('Le diagnostic est obligatoire', 'danger')
        cursor.close()
        conn.close()
        return render_template('doctor_edit_diagnosis.html', record=record, doctor=doctor)
    
    try:
        cursor.execute("""
            UPDATE medicalrecords 
            SET diagnosis = %s, prescription = %s, notes = %s
            WHERE record_id = %s
        """, (diagnosis, prescription, notes, record_id))
        conn.commit()
        flash('Diagnostic modifié avec succès !', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('doctor.view_patient', patient_id=record['patient_id']))
# =====================================================
# EXPORT PDF ORDONNANCE (AJOUT NOUVEAU)
# =====================================================

@doctor_bp.route('/prescription/pdf/<int:record_id>')
@login_required
def prescription_pdf(record_id):
    """Générer un PDF d'ordonnance"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from datetime import datetime
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT mr.*, p.first_name, p.last_name, p.date_of_birth,
               d.first_name as doctor_first_name, d.last_name as doctor_last_name,
               d.specialty
        FROM medicalrecords mr
        JOIN patients p ON mr.patient_id = p.patient_id
        JOIN doctors d ON mr.doctor_id = d.doctor_id
        WHERE mr.record_id = %s AND d.user_id = %s
    """, (record_id, current_user.id))
    
    record = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not record:
        flash('Ordonnance non trouvée', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    # En-tête
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, "ORDONNANCE MÉDICALE")
    
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 80, f"Dr. {record['doctor_first_name']} {record['doctor_last_name']}")
    c.drawString(50, height - 95, f"Spécialité: {record['specialty']}")
    c.drawString(50, height - 110, f"Date: {datetime.now().strftime('%d/%m/%Y')}")
    
    # Patient
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, height - 150, "Patient:")
    c.setFont("Helvetica", 11)
    c.drawString(50, height - 170, f"{record['first_name']} {record['last_name']}")
    
    # Prescription
    if record['prescription']:
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, height - 210, "Prescription:")
        c.setFont("Helvetica", 11)
        y = height - 230
        for line in record['prescription'].split('\n'):
            c.drawString(50, y, f"- {line}")
            y -= 20
    
    # Diagnostic
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y - 20, "Diagnostic:")
    c.setFont("Helvetica", 11)
    y -= 40
    c.drawString(50, y, record['diagnosis'][:80])
    
    # Signature
    c.setFont("Helvetica", 10)
    c.drawString(50, y - 40, "Signature du médecin:")
    c.line(50, y - 45, 200, y - 45)
    
    c.save()
    buffer.seek(0)
    
    from flask import send_file
    return send_file(buffer, mimetype='application/pdf', 
                    as_attachment=True, download_name=f'ordonnance_{record_id}.pdf')
# =====================================================
# API STATISTIQUES DASHBOARD (AJOUT NOUVEAU)
# =====================================================

@doctor_bp.route('/dashboard/stats')
@login_required
def dashboard_stats():
    """API pour les statistiques du dashboard (AJAX)"""
    if current_user.role != 'doctor':
        return jsonify({'error': 'Non autorisé'}), 403
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Erreur technique'}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Médecin non trouvé'}), 404
    
    # Total patients
    cursor.execute("SELECT COUNT(DISTINCT patient_id) as total FROM appointments WHERE doctor_id = %s", (doctor['doctor_id'],))
    total_patients = cursor.fetchone()['total'] or 0
    
    # Total consultations complétées
    cursor.execute("SELECT COUNT(*) as total FROM appointments WHERE doctor_id = %s AND status = 'completed'", (doctor['doctor_id'],))
    total_consultations = cursor.fetchone()['total'] or 0
    
    # Rendez-vous aujourd'hui
    cursor.execute("""
        SELECT COUNT(*) as total FROM appointments 
        WHERE doctor_id = %s AND DATE(appointment_date) = CURDATE() AND status = 'scheduled'
    """, (doctor['doctor_id'],))
    today_appointments = cursor.fetchone()['total'] or 0
    
    # Dossiers médicaux créés ce mois
    cursor.execute("""
        SELECT COUNT(*) as total FROM medicalrecords 
        WHERE doctor_id = %s AND MONTH(created_at) = MONTH(CURDATE())
    """, (doctor['doctor_id'],))
    monthly_records = cursor.fetchone()['total'] or 0
    
    # Rendez-vous à venir
    cursor.execute("""
        SELECT COUNT(*) as total FROM appointments 
        WHERE doctor_id = %s AND appointment_date > NOW() AND status = 'scheduled'
    """, (doctor['doctor_id'],))
    upcoming = cursor.fetchone()['total'] or 0
    
    cursor.close()
    conn.close()
    
    return jsonify({
        'total_patients': total_patients,
        'total_consultations': total_consultations,
        'today_appointments': today_appointments,
        'monthly_records': monthly_records,
        'upcoming_appointments': upcoming,
        'last_update': datetime.now().strftime('%d/%m/%Y %H:%M')
    })
# =====================================================
# GESTION DES PATIENTS - AJOUTER CES ROUTES
# =====================================================

@doctor_bp.route('/patient/add', methods=['GET', 'POST'])
@login_required
def add_patient():
    """Ajouter un nouveau patient"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()
        date_of_birth = request.form.get('date_of_birth', '')
        address = request.form.get('address', '').strip()
        gender = request.form.get('gender', 'M')
        
        if not email or not first_name or not last_name:
            flash('Email, nom et prénom sont obligatoires', 'danger')
            return redirect(url_for('doctor.add_patient'))
        
        from models.user import User
        if User.find_by_email(email):
            flash('Cet email est déjà utilisé', 'danger')
            return redirect(url_for('doctor.add_patient'))
        
        from security.hash import hash_password
        temp_password = hash_password("Patient123!")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO users (email, password_hash, role, is_active, created_at)
                VALUES (%s, %s, 'patient', TRUE, NOW())
            """, (email, temp_password))
            user_id = cursor.lastrowid
            
            cursor.execute("""
                INSERT INTO patients (user_id, first_name, last_name, phone, date_of_birth, address, gender, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
            """, (user_id, first_name, last_name, phone, date_of_birth, address, gender))
            
            conn.commit()
            flash(f'Patient {first_name} {last_name} ajouté avec succès!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Erreur: {str(e)}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('doctor.patients'))
    
    return render_template('doctor_add_patient.html')


@doctor_bp.route('/patient/edit/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def edit_patient(patient_id):
    """Modifier un patient existant"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT p.*, u.email 
        FROM patients p
        JOIN users u ON p.user_id = u.user_id
        WHERE p.patient_id = %s
    """, (patient_id,))
    patient = cursor.fetchone()
    cursor.close()
    
    if not patient:
        flash('Patient non trouvé', 'danger')
        return redirect(url_for('doctor.patients'))
    
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()
        date_of_birth = request.form.get('date_of_birth', '')
        
        try:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE patients SET 
                    first_name = %s, last_name = %s, phone = %s, date_of_birth = %s
                WHERE patient_id = %s
            """, (first_name, last_name, phone, date_of_birth, patient_id))
            conn.commit()
            flash('Patient modifié avec succès!', 'success')
        except Exception as e:
            flash(f'Erreur: {str(e)}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('doctor.patients'))
    
    conn.close()
    return render_template('doctor_edit_patient.html', patient=patient)


@doctor_bp.route('/patient/delete/<int:patient_id>', methods=['POST'])
@login_required
def delete_patient(patient_id):
    """Supprimer un patient"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT user_id FROM patients WHERE patient_id = %s", (patient_id,))
        result = cursor.fetchone()
        if result:
            user_id = result[0]
            cursor.execute("DELETE FROM patients WHERE patient_id = %s", (patient_id,))
            cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        conn.commit()
        flash('Patient supprimé avec succès!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('doctor.patients'))


# =====================================================
# GESTION DES RENDEZ-VOUS - AJOUTER CES ROUTES
# =====================================================

@doctor_bp.route('/appointment/add', methods=['GET', 'POST'])
@login_required
def add_appointment():
    """Ajouter un rendez-vous"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    # Liste des patients
    cursor.execute("""
        SELECT p.patient_id, p.first_name, p.last_name, u.email
        FROM patients p
        JOIN users u ON p.user_id = u.user_id
        WHERE u.role = 'patient'
        ORDER BY p.last_name
    """)
    patients = cursor.fetchall()
    
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        appointment_date = request.form.get('appointment_date')
        appointment_time = request.form.get('appointment_time')
        reason = request.form.get('reason', '')
        status = request.form.get('status', 'scheduled')
        
        appointment_datetime = f"{appointment_date} {appointment_time}:00"
        
        try:
            cursor.execute("""
                INSERT INTO appointments (patient_id, doctor_id, appointment_date, status, reason, created_at)
                VALUES (%s, %s, %s, %s, %s, NOW())
            """, (patient_id, doctor['doctor_id'], appointment_datetime, status, reason))
            conn.commit()
            flash('Rendez-vous ajouté avec succès!', 'success')
            return redirect(url_for('doctor.appointments'))
        except Exception as e:
            flash(f'Erreur: {str(e)}', 'danger')
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_add_appointment.html', patients=patients)


@doctor_bp.route('/appointment/edit/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
def edit_appointment(appointment_id):
    """Modifier un rendez-vous"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT a.*, p.first_name, p.last_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.appointment_id = %s
    """, (appointment_id,))
    appointment = cursor.fetchone()
    
    if not appointment:
        flash('Rendez-vous non trouvé', 'danger')
        return redirect(url_for('doctor.appointments'))
    
    cursor.execute("""
        SELECT p.patient_id, p.first_name, p.last_name
        FROM patients p
        JOIN users u ON p.user_id = u.user_id
        WHERE u.role = 'patient'
        ORDER BY p.last_name
    """)
    patients = cursor.fetchall()
    
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        appointment_date = request.form.get('appointment_date')
        appointment_time = request.form.get('appointment_time')
        reason = request.form.get('reason', '')
        status = request.form.get('status', 'scheduled')
        
        appointment_datetime = f"{appointment_date} {appointment_time}:00"
        
        try:
            cursor.execute("""
                UPDATE appointments 
                SET patient_id = %s, appointment_date = %s, status = %s, reason = %s
                WHERE appointment_id = %s
            """, (patient_id, appointment_datetime, status, reason, appointment_id))
            conn.commit()
            flash('Rendez-vous modifié avec succès!', 'success')
            return redirect(url_for('doctor.appointments'))
        except Exception as e:
            flash(f'Erreur: {str(e)}', 'danger')
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_edit_appointment.html', appointment=appointment, patients=patients)


@doctor_bp.route('/appointment/delete/<int:appointment_id>', methods=['POST'])
@login_required
def delete_appointment(appointment_id):
    """Supprimer un rendez-vous"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("DELETE FROM appointments WHERE appointment_id = %s", (appointment_id,))
        conn.commit()
        flash('Rendez-vous supprimé avec succès!', 'success')
    except Exception as e:
        flash(f'Erreur: {str(e)}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('doctor.appointments'))


@doctor_bp.route('/consultation/new/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
def new_consultation(appointment_id):
    """Créer une consultation médicale"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    cursor.execute("""
        SELECT a.*, p.patient_id, p.first_name, p.last_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.appointment_id = %s
    """, (appointment_id,))
    appointment = cursor.fetchone()
    
    if not appointment:
        flash('Rendez-vous non trouvé', 'danger')
        return redirect(url_for('doctor.appointments'))
    
    if request.method == 'POST':
        diagnosis = request.form.get('diagnosis', '').strip()
        prescription = request.form.get('prescription', '').strip()
        notes = request.form.get('notes', '').strip()
        
        if not diagnosis:
            flash('Le diagnostic est obligatoire', 'danger')
            return redirect(url_for('doctor.new_consultation', appointment_id=appointment_id))
        
        try:
            cursor.execute("""
                INSERT INTO medicalrecords (patient_id, doctor_id, appointment_id, diagnosis, prescription, notes, record_date, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, CURDATE(), NOW())
            """, (appointment['patient_id'], doctor['doctor_id'], appointment_id, diagnosis, prescription, notes))
            
            cursor.execute("UPDATE appointments SET status = 'completed' WHERE appointment_id = %s", (appointment_id,))
            conn.commit()
            flash('Consultation enregistrée avec succès!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Erreur: {str(e)}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('doctor.appointments'))
    
    cursor.close()
    conn.close()
    
    return render_template('doctor_new_consultation.html', appointment=appointment)