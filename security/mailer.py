# security/mailer.py
from flask_mail import Message
from flask import current_app

def send_otp_email(email, otp_code):
    """Envoie l'email OTP"""
    try:
        from app import mail
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="UTF-8"></head>
        <body style="font-family: Arial, sans-serif; text-align: center; padding: 20px;">
            <div style="max-width: 500px; margin: 0 auto; background: #f4f4f4; border-radius: 10px; padding: 30px;">
                <h2 style="color: #667eea;">🏥 NeuroSecure Hospital</h2>
                <p>Votre code de connexion est :</p>
                <div style="font-size: 36px; font-weight: bold; letter-spacing: 5px; color: #667eea; margin: 20px 0;">
                    {otp_code}
                </div>
                <p>Ce code expire dans <strong>5 minutes</strong>.</p>
                <p style="color: #999; font-size: 12px;">Message automatique - Ne pas répondre</p>
            </div>
        </body>
        </html>
        """
        
        msg = Message(
            subject="🔐 Votre code de connexion NeuroSecure",
            recipients=[email],
            html=html_content,
            body=f"Votre code est: {otp_code}"
        )
        mail.send(msg)
        print(f"✅ Email envoyé à {email}")
        return True
    except Exception as e:
        print(f"❌ Erreur envoi email: {e}")
        return False