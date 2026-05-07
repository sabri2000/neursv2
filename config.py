# config.py
import os
from dotenv import load_dotenv

# Charge le fichier .env
load_dotenv()

class Config:
    # Sécurité
    SECRET_KEY = os.environ.get('SECRET_KEY', 'neurosecure-secret-key-2025')
    
    # MySQL
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
    MYSQL_DB = os.environ.get('MYSQL_DB', 'neurosecure_db')
    
    # Email Gmail - Configuration propre
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USE_SSL = False
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'sabriws30@gmail.com')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', 'oxks llbk yktq rjbq')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_USERNAME', 'sabriws30@gmail.com')
    
    @classmethod
    def validate_email_config(cls):
        """Vérifie que la config email est valide"""
        if not cls.MAIL_USERNAME:
            print("❌ MAIL_USERNAME non défini dans .env")
            return False
        if not cls.MAIL_PASSWORD:
            print("❌ MAIL_PASSWORD non défini dans .env")
            return False
        print(f"✅ Email configuré: {cls.MAIL_USERNAME}")
        return True
    # ========== 🆕 AI CONFIGURATION ==========
    # LLM Configuration
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')
    OPENAI_MODEL = 'gpt-4-turbo-preview'
    
    # Alternative LLM (free tier)
    USE_LOCAL_LLM = os.environ.get('USE_LOCAL_LLM', 'False').lower() == 'true'
    LOCAL_LLM_URL = os.environ.get('LOCAL_LLM_URL', 'http://localhost:11434')
    
    # Vector Database
    CHROMA_PERSIST_DIR = './ai_engine/vector_store'
    EMBEDDING_MODEL = 'all-MiniLM-L6-v2'  # 384 dimensions, rapide, efficace
    
    # RAG Configuration
    CHUNK_SIZE = 500
    CHUNK_OVERLAP = 50
    TOP_K_RESULTS = 5
    SIMILARITY_THRESHOLD = 0.7
    
    # Medical Knowledge
    MEDICAL_KNOWLEDGE_PATH = './ai_engine/medical_knowledge/data'
    
    # Real-time
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Celery
    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
    
    # Security Thresholds
    URGENCY_THRESHOLDS = {
        'low': 30,
        'medium': 60,
        'high': 85,
        'critical': 95
    }
    
    @classmethod
    def validate_ai_config(cls):
        """Vérifie que la configuration AI est valide"""
        if not cls.USE_LOCAL_LLM and not cls.OPENAI_API_KEY:
            print("⚠️ OpenAI API key not configured. AI features will be limited.")
            return False
        return True