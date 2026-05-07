# routes/auth_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from models.user import User
from security.hash import hash_password, verify_password
from security.rate_limiter import RateLimiter
from database.db import get_db_connection, log_system_action
from security.waf import waf_protected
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


@auth_bp.route('/login', methods=['GET', 'POST'])
@waf_protected('login')
def login():
    """Page de connexion et traitement du formulaire"""
    if request.method == 'GET':
        return render_template('login.html')
    
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    ip_address = request.remote_addr
    
    # Protection brute force
    if rate_limiter.is_blocked(ip_address, email):
        log_system_action(None, 'BLOCKED_IP', ip_address, "IP bloquée après trop d'échecs")
        flash('Trop de tentatives. Veuillez réessayer dans 15 minutes.', 'danger')
        return render_template('login.html')
    
    # Validation email
    if not validate_email(email):
        flash('Email invalide', 'danger')
        return render_template('login.html')
    
    # Recherche utilisateur
    user_data = User.find_by_email(email)
    
    if not user_data:
        rate_limiter.record_failure(ip_address, email)
        flash('Email ou mot de passe incorrect', 'danger')
        return render_template('login.html')
    
    # Vérification mot de passe
    if not verify_password(password, user_data['password_hash']):
        rate_limiter.record_failure(ip_address, email)
        flash('Email ou mot de passe incorrect', 'danger')
        return render_template('login.html')
    
    # Vérification compte actif
    if not user_data['is_active']:
        log_system_action(user_data['user_id'], 'ACCESS_DENIED', ip_address, "Compte désactivé")
        flash('Votre compte est désactivé. Contactez l\'administrateur.', 'danger')
        return render_template('login.html')
    
    # Création de l'objet User
    user = User(
        user_id=user_data['user_id'],
        email=user_data['email'],
        role=user_data['role'],
        is_active=user_data['is_active']
    )
    
    # Connexion Flask-Login
    login_user(user, remember=True)
    
    # Mise à jour last_login
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("UPDATE Users SET last_login = NOW() WHERE user_id = %s", (user.id,))
            conn.commit()
            cursor.close()
        except Exception as e:
            print(f"⚠️ Erreur mise à jour last_login: {e}")
        finally:
            conn.close()
    
    log_system_action(user.id, 'LOGIN_SUCCESS', ip_address, f"Rôle: {user.role}")
    
    flash(f'Bienvenue {user.email}', 'success')
    
    # Redirection selon rôle
    next_page = request.args.get('next')
    if next_page:
        return redirect(next_page)
    
    if user.role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif user.role == 'doctor':
        return redirect(url_for('doctor.dashboard'))
    else:
        return redirect(url_for('patient.dashboard'))


@auth_bp.route('/register', methods=['GET', 'POST'])
@waf_protected('register')
def register():
    """Page d'inscription avec gestion de tous les rôles"""
    if request.method == 'GET':
        return render_template('register.html')
    
    # Récupération des données du formulaire
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    phone = request.form.get('phone', '').strip()
    date_of_birth = request.form.get('date_of_birth', '')
    role = request.form.get('role', 'patient')
    
    # Champs spécifiques pour les médecins
    specialty = request.form.get('specialty', '').strip()
    license_number = request.form.get('license_number', '').strip()
    consultation_fee = request.form.get('consultation_fee', 50)
    
    ip_address = request.remote_addr
    
    print(f"📝 Tentative d'inscription: {email}, rôle: {role}")
    
    # Validation email
    if not validate_email(email):
        flash('Email invalide', 'danger')
        return render_template('register.html')
    
    # Validation mot de passe
    if password != confirm_password:
        flash('Les mots de passe ne correspondent pas', 'danger')
        return render_template('register.html')
    
    is_valid, msg = validate_password_strength(password)
    if not is_valid:
        flash(msg, 'danger')
        return render_template('register.html')
    
    # Vérifier si l'email existe déjà
    existing_user = User.find_by_email(email)
    if existing_user:
        flash('Cet email est déjà utilisé', 'danger')
        return render_template('register.html')
    
    # Si c'est un médecin, vérifier les champs obligatoires
    if role == 'doctor':
        if not specialty or not license_number:
            flash('La spécialité et le numéro de licence sont obligatoires pour un médecin', 'danger')
            return render_template('register.html')
    
    # Hash du mot de passe
    hashed_password = hash_password(password)
    
    # Connexion à la base de données
    conn = get_db_connection()
    if not conn:
        flash('Erreur technique, veuillez réessayer', 'danger')
        return render_template('register.html')
    
    cursor = conn.cursor()
    
    try:
        # Insertion dans Users
        cursor.execute("""
            INSERT INTO Users (email, password_hash, role, is_active, created_at)
            VALUES (%s, %s, %s, TRUE, NOW())
        """, (email, hashed_password, role))
        
        user_id = cursor.lastrowid
        print(f"✅ User créé avec ID: {user_id}")
        
        # Insertion dans Patients (informations de base pour tous)
        cursor.execute("""
            INSERT INTO Patients (user_id, first_name, last_name, phone, date_of_birth, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, first_name, last_name, phone, date_of_birth))
        print("✅ Informations patient ajoutées")
        
        # Si c'est un médecin, ajouter dans Doctors
        if role == 'doctor':
            cursor.execute("""
                INSERT INTO Doctors (user_id, first_name, last_name, specialty, license_number, phone, consultation_fee, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
            """, (user_id, first_name, last_name, specialty, license_number, phone, consultation_fee))
            print("✅ Informations médecin ajoutées")
        
        conn.commit()
        
        # Journalisation
        log_system_action(user_id, 'ACCOUNT_CREATED', ip_address, f"Rôle: {role}")
        
        flash(f'Inscription réussie ! Vous pouvez vous connecter avec le rôle: {role}', 'success')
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
    """Déconnexion de l'utilisateur"""
    ip_address = request.remote_addr
    log_system_action(current_user.id, 'LOGOUT', ip_address, None)
    logout_user()
    flash('Vous avez été déconnecté', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/profile')
@login_required
def profile():
    """Page de profil utilisateur"""
    return render_template('profile.html', user=current_user)
@auth_bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Changer le mot de passe de l'utilisateur"""
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_new_password = request.form.get('confirm_new_password', '')
    
    # Vérifier le mot de passe actuel
    user_data = User.find_by_email(current_user.email)
    if not verify_password(current_password, user_data['password_hash']):
        flash('Mot de passe actuel incorrect', 'danger')
        return redirect(url_for('auth.profile'))
    
    # Vérifier la confirmation
    if new_password != confirm_new_password:
        flash('Les nouveaux mots de passe ne correspondent pas', 'danger')
        return redirect(url_for('auth.profile'))
    
    # Vérifier la force du mot de passe
    is_valid, msg = validate_password_strength(new_password)
    if not is_valid:
        flash(msg, 'danger')
        return redirect(url_for('auth.profile'))
    
    # Hasher et mettre à jour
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