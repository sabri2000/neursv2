# routes/patient_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from database.db import get_db_connection
from datetime import datetime
import mysql.connector

patient_bp = Blueprint('patient', __name__)

# =====================================================
# DASHBOARD PRINCIPAL
# =====================================================

@patient_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard patient avec vue d'ensemble"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('auth.login'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer les infos du patient
    cursor.execute("""
        SELECT * FROM Patients WHERE user_id = %s
    """, (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.login'))
    
    # Récupérer les prochains rendez-vous (max 5)
    cursor.execute("""
        SELECT a.*, d.first_name as doctor_first_name, d.last_name as doctor_last_name, 
               d.specialty, d.consultation_fee
        FROM Appointments a
        JOIN Doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = %s AND a.status = 'scheduled' AND a.appointment_date >= NOW()
        ORDER BY a.appointment_date ASC
        LIMIT 5
    """, (patient['patient_id'],))
    upcoming_appointments = cursor.fetchall()
    
    # Récupérer les derniers dossiers médicaux (max 3)
    cursor.execute("""
        SELECT mr.*, d.first_name as doctor_first_name, d.last_name as doctor_last_name
        FROM MedicalRecords mr
        JOIN Doctors d ON mr.doctor_id = d.doctor_id
        WHERE mr.patient_id = %s
        ORDER BY mr.record_date DESC
        LIMIT 3
    """, (patient['patient_id'],))
    recent_records = cursor.fetchall()
    
    # Statistiques
    cursor.execute("""
        SELECT COUNT(*) as total FROM Appointments WHERE patient_id = %s
    """, (patient['patient_id'],))
    total_appointments = cursor.fetchone()['total']
    
    cursor.execute("""
        SELECT COUNT(*) as completed FROM Appointments 
        WHERE patient_id = %s AND status = 'completed'
    """, (patient['patient_id'],))
    completed_appointments = cursor.fetchone()['completed']
    
    cursor.close()
    conn.close()
    
    return render_template('patient_dashboard.html',
                         patient=patient,
                         upcoming_appointments=upcoming_appointments,
                         recent_records=recent_records,
                         total_appointments=total_appointments,
                         completed_appointments=completed_appointments)


# =====================================================
# PRISE DE RENDEZ-VOUS
# =====================================================

@patient_bp.route('/appointments/book', methods=['GET', 'POST'])
@login_required
def book_appointment():
    """Prise de rendez-vous"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer les infos du patient
    cursor.execute("SELECT patient_id FROM Patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.dashboard'))
    
    if request.method == 'GET':
        # Afficher le formulaire avec la liste des médecins
        cursor.execute("""
            SELECT doctor_id, first_name, last_name, specialty, consultation_fee
            FROM Doctors
            ORDER BY specialty, last_name
        """)
        doctors = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('book_appointment.html', 
                             doctors=doctors,
                             patient=patient)
    
    # POST : Traitement de la réservation
    doctor_id = request.form.get('doctor_id')
    appointment_date = request.form.get('appointment_date')
    appointment_time = request.form.get('appointment_time')
    reason = request.form.get('reason', '')
    
    # Validation
    if not doctor_id or not appointment_date or not appointment_time:
        flash('Tous les champs sont obligatoires', 'danger')
        return redirect(url_for('patient.book_appointment'))
    
    # Combiner date et heure
    try:
        appointment_datetime = datetime.strptime(f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M")
        
        # Vérifier que la date n'est pas dans le passé
        if appointment_datetime < datetime.now():
            flash('Impossible de prendre un rendez-vous dans le passé', 'danger')
            return redirect(url_for('patient.book_appointment'))
            
    except ValueError:
        flash('Format de date invalide', 'danger')
        return redirect(url_for('patient.book_appointment'))
    
    try:
        # Vérifier que le médecin existe
        cursor.execute("SELECT doctor_id FROM Doctors WHERE doctor_id = %s", (doctor_id,))
        if not cursor.fetchone():
            flash('Médecin invalide', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        # Vérifier que le créneau est disponible
        cursor.execute("""
            SELECT appointment_id FROM Appointments 
            WHERE doctor_id = %s AND appointment_date = %s AND status != 'cancelled'
        """, (doctor_id, appointment_datetime))
        
        if cursor.fetchone():
            flash('Ce créneau horaire n\'est pas disponible', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        # Créer le rendez-vous
        cursor.execute("""
            INSERT INTO Appointments (patient_id, doctor_id, appointment_date, status, reason)
            VALUES (%s, %s, %s, 'scheduled', %s)
        """, (patient['patient_id'], doctor_id, appointment_datetime, reason))
        
        conn.commit()
        flash('Rendez-vous pris avec succès !', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la réservation: {str(e)}', 'danger')
        
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('patient.my_appointments'))


# =====================================================
# MES RENDEZ-VOUS
# =====================================================

@patient_bp.route('/appointments')
@login_required
def my_appointments():
    """Liste de tous les rendez-vous du patient"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer patient_id
    cursor.execute("SELECT patient_id FROM Patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.dashboard'))
    
    # Récupérer tous les rendez-vous
    cursor.execute("""
        SELECT a.*, d.first_name as doctor_first_name, d.last_name as doctor_last_name,
               d.specialty, d.consultation_fee
        FROM Appointments a
        JOIN Doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = %s
        ORDER BY a.appointment_date DESC
    """, (patient['patient_id'],))
    appointments = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('my_appointments.html', 
                         appointments=appointments,
                         patient=patient)


# =====================================================
# ANNULATION DE RENDEZ-VOUS
# =====================================================

@patient_bp.route('/appointments/cancel/<int:appointment_id>', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    """Annuler un rendez-vous"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.my_appointments'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer patient_id
    cursor.execute("SELECT patient_id FROM Patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.my_appointments'))
    
    try:
        # Vérifier que le rendez-vous appartient au patient
        cursor.execute("""
            SELECT appointment_id, status FROM Appointments 
            WHERE appointment_id = %s AND patient_id = %s
        """, (appointment_id, patient['patient_id']))
        
        appointment = cursor.fetchone()
        
        if not appointment:
            flash('Rendez-vous non trouvé', 'danger')
            return redirect(url_for('patient.my_appointments'))
        
        if appointment['status'] == 'cancelled':
            flash('Ce rendez-vous est déjà annulé', 'warning')
            return redirect(url_for('patient.my_appointments'))
        
        if appointment['status'] == 'completed':
            flash('Impossible d\'annuler un rendez-vous déjà effectué', 'danger')
            return redirect(url_for('patient.my_appointments'))
        
        # Annuler le rendez-vous
        cursor.execute("""
            UPDATE Appointments SET status = 'cancelled' 
            WHERE appointment_id = %s
        """, (appointment_id,))
        
        conn.commit()
        flash('Rendez-vous annulé avec succès', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de l\'annulation: {str(e)}', 'danger')
        
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('patient.my_appointments'))


# =====================================================
# MES DOSSIERS MÉDICAUX
# =====================================================

@patient_bp.route('/medical-records')
@login_required
def medical_records():
    """Consultation des dossiers médicaux"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    # Récupérer patient_id
    cursor.execute("SELECT patient_id FROM Patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient introuvable', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.dashboard'))
    
    # Récupérer tous les dossiers médicaux
    cursor.execute("""
        SELECT mr.*, d.first_name as doctor_first_name, d.last_name as doctor_last_name,
               d.specialty
        FROM MedicalRecords mr
        JOIN Doctors d ON mr.doctor_id = d.doctor_id
        WHERE mr.patient_id = %s
        ORDER BY mr.record_date DESC
    """, (patient['patient_id'],))
    medical_records = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('medical_records.html', 
                         medical_records=medical_records,
                         patient=patient)


# =====================================================
# API: RÉCUPÉRER LES CRÉNEAUX DISPONIBLES (AJAX)
# =====================================================

@patient_bp.route('/api/available-slots/<int:doctor_id>')
@login_required
def get_available_slots(doctor_id):
    """API pour récupérer les créneaux disponibles d'un médecin (format JSON)"""
    if current_user.role != 'patient':
        return jsonify({'error': 'Non autorisé'}), 403
    
    date_str = request.args.get('date')
    if not date_str:
        return jsonify({'error': 'Date requise'}), 400
    
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({'error': 'Format de date invalide'}), 400
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Erreur technique'}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    # Créneaux standards (9h à 17h)
    standard_slots = ['09:00', '10:00', '11:00', '14:00', '15:00', '16:00']
    
    # Récupérer les créneaux déjà pris
    cursor.execute("""
        SELECT TIME(appointment_date) as slot_time
        FROM Appointments
        WHERE doctor_id = %s AND DATE(appointment_date) = %s AND status != 'cancelled'
    """, (doctor_id, target_date))
    
    booked_slots = [row['slot_time'].strftime('%H:%M') if row['slot_time'] else '' for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    
    # Filtrer les créneaux disponibles
    available_slots = [slot for slot in standard_slots if slot not in booked_slots]
    
    return jsonify({'available_slots': available_slots})