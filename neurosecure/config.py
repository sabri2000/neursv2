# config.py
import os
from dotenv import load_dotenv

# Charge les variables depuis un fichier .env (à créer à la racine)
load_dotenv()

class Config:
    # Clé secrète pour les sessions Flask et la sécurité (WTF, etc.)
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'une-cle-par-defaut-tres-difficile-a-deviner-pour-le-developpement'
    
    # Configuration de la base de données
    MYSQL_HOST = os.environ.get('MYSQL_HOST') or 'localhost'
    MYSQL_USER = os.environ.get('MYSQL_USER') or 'root'
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD') or ''  # Mot de passe par défaut XAMPP/WAMP
    MYSQL_DB = os.environ.get('MYSQL_DB') or 'neurosecure_db'
    
    # Désactiver le tracking de modifications pour les templates (performance)
    TEMPLATES_AUTO_RELOAD = True