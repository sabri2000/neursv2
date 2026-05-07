# app.py - VERSION COMPLÈTE AVEC CLINICAL BLUEPRINT
from flask import Flask, render_template, request, redirect, url_for
from flask_login import LoginManager, login_required, current_user
from flask_mail import Mail
import logging
import os

# =====================================================
# 1. CRÉATION DE L'APPLICATION (D'ABORD !)
# =====================================================
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'neurosecure_secret_key_2024')

# =====================================================
# 2. CONFIGURATION EMAIL
# =====================================================
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = 'sabriws30@gmail.com'
app.config['MAIL_PASSWORD'] = 'kpgbqfvvqqlflttu'
app.config['MAIL_DEFAULT_SENDER'] = 'sabriws30@gmail.com'

# =====================================================
# 3. INITIALISATION FLASK-MAIL
# =====================================================
mail = Mail(app)
print("📧 Flask-Mail initialisé avec succès")

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =====================================================
# 4. MONITORING
# =====================================================
try:
    from monitoring.system_monitor import monitor
    monitor.start_background_collection(interval_seconds=10)
    print("✅ System monitoring started")
except ImportError:
    print("⚠️ Monitoring non disponible")

# =====================================================
# 5. FLASK-LOGIN CONFIGURATION
# =====================================================
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Veuillez vous connecter pour accéder à cette page'
login_manager.login_message_category = 'warning'

# =====================================================
# 6. USER LOADER
# =====================================================
try:
    from models.user import User
    @login_manager.user_loader
    def load_user(user_id):
        return User.get(user_id)
    logger.info("✅ User model loaded successfully")
except ImportError:
    logger.warning("User model not found")

# =====================================================
# 7. FIREWALL
# =====================================================
try:
    from security.firewall import firewall_middleware
    @app.before_request
    def before_request():
        if request.path.startswith('/static'):
            return None
        if request.path.startswith('/auth/login') or request.path.startswith('/auth/register'):
            return None
        result = firewall_middleware()
        return result if result else None
    logger.info("✅ Firewall middleware registered")
except ImportError:
    print("⚠️ Firewall non disponible")

# =====================================================
# 8. REGISTER BLUEPRINTS (APRÈS création de app)
# =====================================================
try:
    from routes.auth_routes import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')
    logger.info("✅ Auth blueprint registered")
except ImportError as e:
    logger.warning(f"Auth blueprint not found: {e}")

try:
    from routes.patient_routes import patient_bp
    app.register_blueprint(patient_bp, url_prefix='/patient')
    logger.info("✅ Patient blueprint registered")
except ImportError:
    pass

try:
    from routes.doctor_routes import doctor_bp
    app.register_blueprint(doctor_bp, url_prefix='/doctor')
    logger.info("✅ Doctor blueprint registered")
except ImportError:
    pass

try:
    from routes.admin_routes import admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')
    logger.info("✅ Admin blueprint registered")
except ImportError:
    pass

# =====================================================
# 🆕 IMPORT ET ENREGISTREMENT DU BLUEPRINT AI
# =====================================================
try:
    from routes.ai_routes import ai_bp
    app.register_blueprint(ai_bp, url_prefix='/ai')
    logger.info("✅ AI blueprint registered")
except ImportError as e:
    logger.warning(f"AI blueprint not found: {e}")

# =====================================================
# 🆕 IMPORT ET ENREGISTREMENT DU BLUEPRINT CLINICAL (AJOUT ICI!)
# =====================================================
try:
    from routes.clinical_routes import clinical_bp
    app.register_blueprint(clinical_bp, url_prefix='/clinical')
    logger.info("✅ Clinical blueprint registered")
except ImportError as e:
    logger.warning(f"Clinical blueprint not found: {e}")

# =====================================================
# 9. ROUTES PRINCIPALES
# =====================================================

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/health')
def health_check():
    return {'status': 'ok', 'message': 'NeuroSecure is running'}

@app.route('/doctor')
@login_required
def doctor_redirect():
    if current_user.role == 'doctor':
        return redirect(url_for('doctor.dashboard'))
    else:
        return redirect(url_for('auth.login'))

# =====================================================
# 10. ROUTE DE TEST EMAIL
# =====================================================

@app.route('/test-mail')
def test_mail():
    """Teste l'envoi d'email"""
    try:
        from flask_mail import Message
        msg = Message(
            subject="🧪 Test NeuroSecure - Configuration email",
            recipients=["sabriws30@gmail.com"],
            body="Ceci est un test. Si vous recevez cet email, votre configuration fonctionne !"
        )
        mail.send(msg)
        return """
        <h2>✅ Email de test envoyé avec succès !</h2>
        <p>Vérifiez votre boîte de réception (et les spams).</p>
        <p><a href="/auth/login-otp">Retour à la connexion OTP</a></p>
        """
    except Exception as e:
        return f"""
        <h2>❌ Erreur d'envoi</h2>
        <p>Message d'erreur: {str(e)}</p>
        <p>Vérifiez votre mot de passe d'application Gmail.</p>
        """

# =====================================================
# 11. MAIN
# =====================================================

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 NEUROSECURE HOSPITAL SYSTEM")
    print("=" * 50)
    print(f"📍 http://127.0.0.1:5000")
    print(f"📧 Test email: http://127.0.0.1:5000/test-mail")
    print(f"🔐 Connexion OTP: http://127.0.0.1:5000/auth/login-otp")
    print(f"🤖 Assistant IA: http://127.0.0.1:5000/ai/chatbot")
    print(f"🩺 Clinical RAG: http://127.0.0.1:5000/clinical/dashboard")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)