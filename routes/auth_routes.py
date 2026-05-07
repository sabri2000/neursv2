# routes/auth_routes.py - VERSION CORRIGÉE SANS DOUBLONS
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from models.user import User
from security.hash import hash_password, verify_password
from security.rate_limiter import RateLimiter
from database.db import get_db_connection, log_system_action
from security.waf import waf_protected
from security.otp_manager import otp_manager
from security.mailer import send_otp_email
import re
from datetime import datetime

auth_bp = Blueprint('auth', __name__)
rate_limiter = RateLimiter()


def validate_email(email):
    """Validation basique d'email"""
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email) is not None


def validate_password_strength(password):
    """Vérifie la force du mot de passe"""
    if len(password) < 8:
        return False, "Le mot de passe doit contenir au moins 8 caractères"
    if not re.search(r'[A-Z]', password):
        return False, "Le mot de passe doit contenir au moins une majuscule"
    if not re.search(r'[a-z]', password):
        return False, "Le mot de passe doit contenir au moins une minuscule"
    if not re.search(r'\d', password):
        return False, "Le mot de passe doit contenir au moins un chiffre"
    return True, "OK"


# =====================================================
# ROUTES AUTHENTIFICATION CLASSIQUE
# =====================================================

@auth_bp.route('/login', methods=['GET', 'POST'])
@waf_protected('login')
def login():
    """Page de connexion - Redirection directe vers OTP"""
    
    # GET: Afficher le formulaire
    if request.method == 'GET':
        return render_template('login.html')
    
    # POST: Rediriger vers la page OTP
    # (Optionnel: sauvegarder l'email pour l'afficher sur la page OTP)
    email = request.form.get('email', '').strip()
    if email:
        session['login_email'] = email
    
    flash('📧 Veuillez entrer le code reçu par email', 'info')
    return redirect(url_for('auth.login_otp'))
@auth_bp.route('/register', methods=['GET', 'POST'])
@waf_protected('register')
def register():
    """Page d'inscription - UNIQUEMENT POUR LES PATIENTS"""
    if request.method == 'GET':
        return render_template('register.html')
    
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    phone = request.form.get('phone', '').strip()
    date_of_birth = request.form.get('date_of_birth', '')
    
    role = 'patient'
    ip_address = request.remote_addr
    
    print(f"📝 Tentative d'inscription patient: {email}")
    
    if not validate_email(email):
        flash('Email invalide', 'danger')
        return render_template('register.html')
    
    if password != confirm_password:
        flash('Les mots de passe ne correspondent pas', 'danger')
        return render_template('register.html')
    
    is_valid, msg = validate_password_strength(password)
    if not is_valid:
        flash(msg, 'danger')
        return render_template('register.html')
    
    existing_user = User.find_by_email(email)
    if existing_user:
        flash('Cet email est déjà utilisé', 'danger')
        return render_template('register.html')
    
    hashed_password = hash_password(password)
    
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique, veuillez réessayer', 'danger')
        return render_template('register.html')
    
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO Users (email, password_hash, role, is_active, created_at)
            VALUES (%s, %s, 'patient', TRUE, NOW())
        """, (email, hashed_password))
        
        user_id = cursor.lastrowid
        print(f"✅ Patient créé avec ID: {user_id}")
        
        cursor.execute("""
            INSERT INTO Patients (user_id, first_name, last_name, phone, date_of_birth, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, first_name, last_name, phone, date_of_birth))
        
        conn.commit()
        log_system_action(user_id, 'ACCOUNT_CREATED', ip_address, "Rôle: patient")
        
        flash('Inscription réussie ! Vous pouvez vous connecter.', 'success')
        return redirect(url_for('auth.login'))
        
    except Exception as e:
        conn.rollback()
        print(f"❌ ERREUR lors de l'inscription: {str(e)}")
        flash(f'Erreur technique: {str(e)}', 'danger')
        return render_template('register.html')
    finally:
        cursor.close()
        conn.close()


@auth_bp.route('/logout')
@login_required
def logout():
    ip_address = request.remote_addr
    log_system_action(current_user.id, 'LOGOUT', ip_address, None)
    logout_user()
    flash('Vous avez été déconnecté', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user)


@auth_bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_new_password = request.form.get('confirm_new_password', '')
    
    user_data = User.find_by_email(current_user.email)
    if not verify_password(current_password, user_data['password_hash']):
        flash('Mot de passe actuel incorrect', 'danger')
        return redirect(url_for('auth.profile'))
    
    if new_password != confirm_new_password:
        flash('Les nouveaux mots de passe ne correspondent pas', 'danger')
        return redirect(url_for('auth.profile'))
    
    is_valid, msg = validate_password_strength(new_password)
    if not is_valid:
        flash(msg, 'danger')
        return redirect(url_for('auth.profile'))
    
    new_hashed = hash_password(new_password)
    
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Users SET password_hash = %s WHERE user_id = %s", (new_hashed, current_user.id))
        conn.commit()
        cursor.close()
        conn.close()
        flash('Mot de passe changé avec succès', 'success')
    else:
        flash('Erreur technique', 'danger')
    
    return redirect(url_for('auth.profile'))


# =====================================================
# ROUTES OTP (PAS DE DOUBLONS !)
# =====================================================

@auth_bp.route('/login-otp', methods=['GET'])
def login_otp():
    """Page de vérification OTP"""
    
    # Récupérer l'email depuis la session
    email = session.get('login_email', 'votre email')
    
    return render_template('login_otp.html', email=email)
@auth_bp.route('/send-otp', methods=['POST'])
def send_otp():
    """Envoie un code OTP (API JSON)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Données invalides'}), 400
        
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({'success': False, 'message': 'Email requis'}), 400
        
        user = User.find_by_email(email)
        if not user:
            return jsonify({'success': False, 'message': 'Aucun compte avec cet email'}), 404
        
        can_request, msg = otp_manager.can_request_otp(email)
        if not can_request:
            return jsonify({'success': False, 'message': msg}), 429
        
        otp_code = otp_manager.generate_otp()
        if not otp_manager.store_otp_in_db(email, otp_code):
            return jsonify({'success': False, 'message': 'Erreur technique'}), 500
        
        if send_otp_email(email, otp_code):
            session['otp_email'] = email
            return jsonify({'success': True, 'message': f'Code envoyé à {email}'})
        else:
            return jsonify({'success': False, 'message': 'Erreur envoi email'}), 500
            
    except Exception as e:
        print(f"❌ send_otp error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@auth_bp.route('/verify-otp', methods=['POST'])
def verify_otp():
    """Vérifie le code OTP (API JSON) - UNE SEULE VERSION !"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Données invalides'}), 400
        
        email = data.get('email', '').strip().lower()
        otp_code = data.get('otp_code', '').strip()
        
        if not email or not otp_code:
            return jsonify({'success': False, 'message': 'Email et code requis'}), 400
        
        is_valid, message, user_data = otp_manager.verify_otp(email, otp_code)
        
        if is_valid and user_data:
            user = User(
                user_id=user_data['user_id'],
                email=user_data['email'],
                role=user_data['role'],
                is_active=user_data['is_active']
            )
            login_user(user, remember=True)
            session.pop('otp_email', None)
            
            # Mise à jour last_login
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE Users SET last_login = NOW() WHERE user_id = %s", (user.id,))
                conn.commit()
                cursor.close()
                conn.close()
            
            if user.role == 'admin':
                redirect_url = url_for('admin.dashboard')
            elif user.role == 'doctor':
                redirect_url = url_for('doctor.dashboard')
            else:
                redirect_url = url_for('patient.dashboard')
            
            return jsonify({'success': True, 'message': 'Connexion réussie', 'redirect_url': redirect_url})
        else:
            return jsonify({'success': False, 'message': message}), 400
            
    except Exception as e:
        print(f"❌ verify_otp error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@auth_bp.route('/request-otp', methods=['GET', 'POST'])
def request_otp():
    """Version alternative avec formulaires HTML (pas JSON)"""
    if request.method == 'GET':
        return render_template('otp_login.html')
    
    email = request.form.get('email', '').strip()
    if not email:
        flash('Email requis', 'danger')
        return render_template('otp_login.html')
    
    user = User.find_by_email(email)
    if not user:
        flash('Email non trouvé', 'danger')
        return render_template('otp_login.html')
    
    can_request, msg = otp_manager.can_request_otp(email)
    if not can_request:
        flash(msg, 'danger')
        return render_template('otp_login.html')
    
    otp_code = otp_manager.generate_otp()
    otp_manager.store_otp_in_db(email, otp_code)
    
    if send_otp_email(email, otp_code):
        flash('Code envoyé par email', 'success')
        return render_template('otp_verify.html', email=email)
    else:
        flash('Erreur lors de l\'envoi', 'danger')
        return render_template('otp_login.html')