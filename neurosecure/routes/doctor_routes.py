# routes/doctor_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from database.db import get_db_connection
from datetime import datetime
import mysql.connector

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
    
    # Récupérer les infos du médecin
    cursor.execute("SELECT * FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.login'))
    
    # Rendez-vous d'aujourd'hui
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone, p.date_of_birth
        FROM Appointments a
        JOIN Patients p ON a.patient_id = p.patient_id
        WHERE a.doctor_id = %s AND DATE(a.appointment_date) = CURDATE()
        ORDER BY a.appointment_date ASC
    """, (doctor['doctor_id'],))
    today_appointments = cursor.fetchall()
    
    # Prochains rendez-vous
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone
        FROM Appointments a
        JOIN Patients p ON a.patient_id = p.patient_id
        WHERE a.doctor_id = %s AND DATE(a.appointment_date) > CURDATE() AND a.status = 'scheduled'
        ORDER BY a.appointment_date ASC
        LIMIT 10
    """, (doctor['doctor_id'],))
    upcoming_appointments = cursor.fetchall()
    
    # Statistiques
    cursor.execute("""
        SELECT COUNT(DISTINCT patient_id) as total_patients 
        FROM Appointments WHERE doctor_id = %s
    """, (doctor['doctor_id'],))
    total_patients = cursor.fetchone()['total_patients']
    
    cursor.execute("""
        SELECT COUNT(*) as total_appointments FROM Appointments WHERE doctor_id = %s
    """, (doctor['doctor_id'],))
    total_appointments = cursor.fetchone()['total_appointments']
    
    cursor.execute("""
        SELECT COUNT(*) as completed_today FROM Appointments 
        WHERE doctor_id = %s AND DATE(appointment_date) = CURDATE() AND status = 'completed'
    """, (doctor['doctor_id'],))
    completed_today = cursor.fetchone()['completed_today']
    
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
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT DISTINCT p.*, 
               (SELECT MAX(appointment_date) FROM Appointments a2 
                WHERE a2.patient_id = p.patient_id AND a2.doctor_id = %s) as last_visit,
               (SELECT COUNT(*) FROM Appointments a3 
                WHERE a3.patient_id = p.patient_id AND a3.doctor_id = %s) as total_visits
        FROM Patients p
        JOIN Appointments a ON p.patient_id = a.patient_id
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
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT a.*, p.first_name as patient_first_name, p.last_name as patient_last_name,
               p.phone as patient_phone, p.date_of_birth
        FROM Appointments a
        JOIN Patients p ON a.patient_id = p.patient_id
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
# COMPLÉTER UN RENDEZ-VOUS
# =====================================================

@doctor_bp.route('/appointments/complete/<int:appointment_id>', methods=['POST'])
@login_required
def complete_appointment(appointment_id):
    """Marquer un rendez-vous comme complété"""
    if current_user.role != 'doctor':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('doctor.appointments'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.appointments'))
    
    try:
        cursor.execute("""
            SELECT appointment_id, status FROM Appointments 
            WHERE appointment_id = %s AND doctor_id = %s
        """, (appointment_id, doctor['doctor_id']))
        appointment = cursor.fetchone()
        
        if not appointment:
            flash('Rendez-vous non trouvé', 'danger')
            return redirect(url_for('doctor.appointments'))
        
        if appointment['status'] == 'completed':
            flash('Ce rendez-vous est déjà complété', 'warning')
            return redirect(url_for('doctor.appointments'))
        
        cursor.execute("UPDATE Appointments SET status = 'completed' WHERE appointment_id = %s", (appointment_id,))
        conn.commit()
        flash('Rendez-vous marqué comme complété', 'success')
        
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
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT COUNT(*) as has_consulted FROM Appointments 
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
        FROM Patients p
        JOIN Users u ON p.user_id = u.user_id
        WHERE p.patient_id = %s
    """, (patient_id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT * FROM Appointments 
        WHERE patient_id = %s AND doctor_id = %s
        ORDER BY appointment_date DESC
    """, (patient_id, doctor['doctor_id']))
    appointments = cursor.fetchall()
    
    cursor.execute("""
        SELECT * FROM MedicalRecords 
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
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("""
        SELECT COUNT(*) as has_consulted FROM Appointments 
        WHERE patient_id = %s AND doctor_id = %s
    """, (patient_id, doctor['doctor_id']))
    has_consulted = cursor.fetchone()['has_consulted']
    
    if has_consulted == 0:
        flash('Vous n\'avez pas accès à ce patient', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.patients'))
    
    cursor.execute("SELECT first_name, last_name FROM Patients WHERE patient_id = %s", (patient_id,))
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
            INSERT INTO MedicalRecords (patient_id, doctor_id, diagnosis, prescription, notes, record_date)
            VALUES (%s, %s, %s, %s, %s, %s)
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
    
    cursor.execute("SELECT doctor_id FROM Doctors WHERE user_id = %s", (current_user.id,))
    doctor = cursor.fetchone()
    
    if not doctor:
        flash('Profil médecin introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('doctor.dashboard'))
    
    cursor.execute("""
        SELECT mr.*, p.first_name, p.last_name
        FROM MedicalRecords mr
        JOIN Patients p ON mr.patient_id = p.patient_id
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
            UPDATE MedicalRecords 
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