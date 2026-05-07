# database/init_db.py - Version améliorée
import mysql.connector
from mysql.connector import Error
import sys
import os

# Ajoute le chemin parent pour importer config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

def execute_sql_script(connection, sql_file_path):
    """Exécute un fichier .sql ligne par ligne."""
    try:
        cursor = connection.cursor()
        with open(sql_file_path, 'r', encoding='utf-8') as file:
            sql_script = file.read()
        
        # Sépare les instructions SQL
        statements = sql_script.split(';')
        
        for statement in statements:
            statement = statement.strip()
            if statement and not statement.startswith('--'):
                try:
                    cursor.execute(statement)
                except Error as e:
                    print(f"   ⚠️ Requête ignorée: {e}")
        
        connection.commit()
        cursor.close()
        print(f"✅ Script {sql_file_path} exécuté avec succès.")
        return True
    except Error as e:
        print(f"❌ Erreur lors de l'exécution du script: {e}")
        return False

def init_database():
    """Initialise la base de données à partir de schema.sql"""
    print("\n*** INITIALISATION DE LA BASE DE DONNÉES NeuroSecure ***\n")
    
    # Vérifier la connexion sans base spécifique
    try:
        print(f"Connexion à MySQL sur {config.Config.MYSQL_HOST}...")
        connection = mysql.connector.connect(
            host=config.Config.MYSQL_HOST,
            user=config.Config.MYSQL_USER,
            password=config.Config.MYSQL_PASSWORD,
            connection_timeout=5
        )
        print("✅ Connexion au serveur MySQL réussie!\n")
    except Error as e:
        print(f"❌ ERREUR: Impossible de se connecter à MySQL: {e}")
        print("\nSolutions:")
        print("  1. Démarrez XAMPP/WAMP (service MySQL)")
        print("  2. Vérifiez les identifiants dans config.py")
        print("  3. Vérifiez que MySQL est installé")
        return False
    
    cursor = connection.cursor()
    
    # Créer la base de données si elle n'existe pas
    print(f"Création de la base '{config.Config.MYSQL_DB}' si nécessaire...")
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {config.Config.MYSQL_DB}")
    cursor.execute(f"USE {config.Config.MYSQL_DB}")
    print(f"✅ Base '{config.Config.MYSQL_DB}' prête\n")
    
    # Exécuter le schema.sql
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    
    if not os.path.exists(schema_path):
        print(f"❌ Fichier {schema_path} introuvable!")
        return False
    
    print("Création des tables...")
    if execute_sql_script(connection, schema_path):
        print("\n🎉 BASE DE DONNÉES INITIALISÉE AVEC SUCCÈS!")
        
        # Afficher les tables créées
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print(f"\nTables créées ({len(tables)}):")
        for table in tables:
            print(f"  - {table[0]}")
        
        cursor.close()
        connection.close()
        return True
    else:
        print("\n❌ Échec de l'initialisation")
        cursor.close()
        connection.close()
        return False

if __name__ == "__main__":
    success = init_database()
    sys.exit(0 if success else 1)