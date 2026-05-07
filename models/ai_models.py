# models/ai_models.py - Modèles pour l'IA médicale
from datetime import datetime
from database.db import get_db_connection
import json

class AISession:
    """Gestionnaire de sessions IA"""
    
    @staticmethod
    def create_session(user_id, patient_id):
        """Crée une nouvelle session IA"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO ai_sessions (user_id, patient_id, session_status, created_at)
            VALUES (%s, %s, 'active', NOW())
        """, (user_id, patient_id))
        
        session_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        
        return session_id
    
    @staticmethod
    def get_active_session(patient_id):
        """Récupère la session active d'un patient"""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT * FROM ai_sessions 
            WHERE patient_id = %s AND session_status = 'active'
            ORDER BY created_at DESC LIMIT 1
        """, (patient_id,))
        
        session = cursor.fetchone()
        cursor.close()
        conn.close()
        
        return session
    
    @staticmethod
    def close_session(session_id):
        """Ferme une session IA"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE ai_sessions 
            SET session_status = 'completed', completed_at = NOW()
            WHERE session_id = %s
        """, (session_id,))
        
        conn.commit()
        cursor.close()
        conn.close()


class ChatbotMessage:
    """Gestionnaire des messages chatbot"""
    
    @staticmethod
    def save_message(session_id, sender, message, message_type='text', metadata=None):
        """Sauvegarde un message dans la base"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        metadata_json = json.dumps(metadata) if metadata else None
        
        cursor.execute("""
            INSERT INTO chatbot_messages (session_id, sender, message, message_type, metadata, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (session_id, sender, message, message_type, metadata_json))
        
        message_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        
        return message_id
    
    @staticmethod
    def get_conversation_history(session_id, limit=50):
        """Récupère l'historique de la conversation"""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT * FROM chatbot_messages 
            WHERE session_id = %s 
            ORDER BY created_at ASC
            LIMIT %s
        """, (session_id, limit))
        
        messages = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return messages


class AIAssessment:
    """Gestionnaire des analyses IA"""
    
    @staticmethod
    def create_assessment(session_id, patient_id, symptoms_summary, extracted_symptoms,
                          disease_hypotheses, urgency_score, urgency_level, 
                          ai_summary, recommendations, rag_context):
        """Crée une nouvelle analyse IA"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO ai_assessments (
                session_id, patient_id, symptoms_summary, extracted_symptoms,
                disease_hypotheses, urgency_score, urgency_level, ai_summary,
                recommendations, rag_context_used, llm_model_used, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        """, (
            session_id, patient_id, symptoms_summary,
            json.dumps(extracted_symptoms), json.dumps(disease_hypotheses),
            urgency_score, urgency_level, ai_summary,
            recommendations, rag_context, 'gpt-4'
        ))
        
        assessment_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        
        return assessment_id
    
    @staticmethod
    def get_by_patient(patient_id, limit=10):
        """Récupère les analyses d'un patient"""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT * FROM ai_assessments 
            WHERE patient_id = %s 
            ORDER BY created_at DESC
            LIMIT %s
        """, (patient_id, limit))
        
        assessments = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return assessments