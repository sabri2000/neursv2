# routes/patient_routes.py - Version complète
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from database.db import get_db_connection
from datetime import datetime
import mysql.connector

patient_bp = Blueprint('patient', __name__, url_prefix='/patient')

@patient_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard patient"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('auth.login'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT p.*, u.email 
        FROM patients p 
        JOIN users u ON p.user_id = u.user_id 
        WHERE p.user_id = %s
    """, (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.logout'))
    
    cursor.execute("""
        SELECT a.*, 
               d.first_name as doctor_first_name, 
               d.last_name as doctor_last_name,
               d.specialty
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = %s AND a.status = 'scheduled' AND a.appointment_date > NOW()
        ORDER BY a.appointment_date ASC
        LIMIT 5
    """, (patient['patient_id'],))
    upcoming_appointments = cursor.fetchall()
    
    cursor.execute("""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed
        FROM appointments
        WHERE patient_id = %s
    """, (patient['patient_id'],))
    stats = cursor.fetchone()
    
    cursor.execute("""
        SELECT mr.*, 
               d.first_name as doctor_first_name, 
               d.last_name as doctor_last_name
        FROM medicalrecords mr
        JOIN doctors d ON mr.doctor_id = d.doctor_id
        WHERE mr.patient_id = %s
        ORDER BY mr.record_date DESC
        LIMIT 3
    """, (patient['patient_id'],))
    recent_records = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('patient_dashboard.html',
                         patient=patient,
                         upcoming_appointments=upcoming_appointments,
                         total_appointments=stats['total'] or 0,
                         completed_appointments=stats['completed'] or 0,
                         recent_records=recent_records)


@patient_bp.route('/book-appointment', methods=['GET', 'POST'])
@login_required
def book_appointment():
    """Prendre un rendez-vous"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT patient_id FROM patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.logout'))
    
    if request.method == 'POST':
        doctor_id = request.form.get('doctor_id')
        appointment_date = request.form.get('appointment_date')
        appointment_time = request.form.get('appointment_time')
        reason = request.form.get('reason', '')
        
        if not doctor_id or not appointment_date or not appointment_time:
            flash('Tous les champs sont requis', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        try:
            appointment_datetime = datetime.strptime(f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M")
        except ValueError:
            flash('Format de date invalide', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        if appointment_datetime < datetime.now():
            flash('La date du rendez-vous ne peut pas être dans le passé', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        cursor.execute("SELECT doctor_id FROM doctors WHERE doctor_id = %s", (doctor_id,))
        if not cursor.fetchone():
            flash('Médecin invalide', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        cursor.execute("""
            SELECT appointment_id FROM appointments 
            WHERE doctor_id = %s AND appointment_date = %s
        """, (doctor_id, appointment_datetime))
        if cursor.fetchone():
            flash('Ce créneau est déjà pris. Veuillez choisir une autre date ou heure', 'danger')
            return redirect(url_for('patient.book_appointment'))
        
        try:
            cursor.execute("""
                INSERT INTO appointments (patient_id, doctor_id, appointment_date, status, reason, created_at)
                VALUES (%s, %s, %s, 'scheduled', %s, NOW())
            """, (patient['patient_id'], doctor_id, appointment_datetime, reason))
            conn.commit()
            
            cursor.execute("""
                INSERT INTO systemlogs (user_id, action, ip_address, details, timestamp)
                VALUES (%s, 'APPOINTMENT_CREATED', %s, %s, NOW())
            """, (current_user.id, request.remote_addr, f"RDV créé avec médecin ID {doctor_id} le {appointment_datetime}"))
            conn.commit()
            
            flash('Rendez-vous confirmé avec succès!', 'success')
            return redirect(url_for('patient.my_appointments'))
            
        except mysql.connector.Error as e:
            conn.rollback()
            flash(f'Erreur lors de la création du rendez-vous: {str(e)}', 'danger')
            return redirect(url_for('patient.book_appointment'))
    
    cursor.execute("""
        SELECT doctor_id, first_name, last_name, specialty 
        FROM doctors 
        ORDER BY specialty, first_name
    """)
    doctors = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    min_date = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('book_appointment.html', 
                         doctors=doctors,
                         min_date=min_date)


@patient_bp.route('/my-appointments')
@login_required
def my_appointments():
    """Mes rendez-vous"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT patient_id FROM patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.logout'))
    
    cursor.execute("""
        SELECT a.*, 
               d.first_name as doctor_first_name, 
               d.last_name as doctor_last_name,
               d.specialty
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = %s
        ORDER BY a.appointment_date DESC
    """, (patient['patient_id'],))
    appointments = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('my_appointments.html', appointments=appointments)


@patient_bp.route('/cancel-appointment/<int:appointment_id>', methods=['POST'])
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
    
    cursor.execute("""
        SELECT a.*, p.user_id 
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        WHERE a.appointment_id = %s AND p.user_id = %s
    """, (appointment_id, current_user.id))
    
    appointment = cursor.fetchone()
    
    if not appointment:
        flash('Rendez-vous non trouvé ou accès non autorisé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.my_appointments'))
    
    if appointment['status'] != 'scheduled':
        flash('Seuls les rendez-vous programmés peuvent être annulés', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('patient.my_appointments'))
    
    try:
        cursor.execute("""
            UPDATE appointments 
            SET status = 'cancelled', updated_at = NOW()
            WHERE appointment_id = %s
        """, (appointment_id,))
        conn.commit()
        
        cursor.execute("""
            INSERT INTO systemlogs (user_id, action, ip_address, details, timestamp)
            VALUES (%s, 'APPOINTMENT_CANCELLED', %s, %s, NOW())
        """, (current_user.id, request.remote_addr, f"RDV {appointment_id} annulé"))
        conn.commit()
        
        flash('Rendez-vous annulé avec succès', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de l\'annulation: {str(e)}', 'danger')
    
    cursor.close()
    conn.close()
    
    return redirect(url_for('patient.my_appointments'))


@patient_bp.route('/medical-records')
@login_required
def medical_records():
    """Dossiers médicaux du patient"""
    if current_user.role != 'patient':
        flash('Accès non autorisé', 'danger')
        return redirect(url_for('auth.login'))
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT patient_id FROM patients WHERE user_id = %s", (current_user.id,))
    patient = cursor.fetchone()
    
    if not patient:
        flash('Profil patient non trouvé', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('auth.logout'))
    
    cursor.execute("""
        SELECT mr.*, 
               d.first_name as doctor_first_name, 
               d.last_name as doctor_last_name,
               d.specialty
        FROM medicalrecords mr
        JOIN doctors d ON mr.doctor_id = d.doctor_id
        WHERE mr.patient_id = %s
        ORDER BY mr.record_date DESC
    """, (patient['patient_id'],))
    records = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('medical_records.html', medical_records=records)