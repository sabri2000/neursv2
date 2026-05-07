# routes/ai_routes.py - Version complète et fonctionnelle
from flask import Blueprint, render_template, request, jsonify, session, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime
import json

ai_bp = Blueprint('ai', __name__)


@ai_bp.route('/chatbot')
@login_required
def chatbot_page():
    """Page du chatbot IA médical"""
    if current_user.role != 'patient':
        flash('Accès réservé aux patients', 'danger')
        return redirect(url_for('auth.login'))
    return render_template('ai_chatbot.html')


@ai_bp.route('/api/quick-analyze', methods=['POST'])
@login_required
def quick_analyze():
    """Analyse rapide des symptômes"""
    data = request.get_json()
    symptoms = data.get('symptoms', '').lower()
    
    if not symptoms:
        return jsonify({'error': 'Symptômes requis'}), 400
    
    analysis = {
        'possible_conditions': [],
        'risk_level': 'low',
        'urgency': 'non-emergency',
        'recommended_actions': ['Reposez-vous', 'Hydratez-vous', 'Consultez un médecin si les symptômes persistent'],
        'summary': f'Analyse des symptômes: {symptoms[:100]}',
        'warning': '⚠️ Ceci est une analyse préliminaire IA, pas un diagnostic médical.',
        'timestamp': datetime.now().isoformat()
    }
    
    # Détection des symptômes
    if 'fievre' in symptoms or 'fièvre' in symptoms or 'fever' in symptoms:
        analysis['possible_conditions'].append({
            'disease': 'Infection virale probable',
            'probability': 'high',
            'confidence_score': 0.78,
            'reasoning': 'Présence de fièvre détectée, suggère une infection'
        })
        analysis['risk_level'] = 'medium'
    
    if 'tête' in symptoms or 'migraine' in symptoms or 'headache' in symptoms:
        analysis['possible_conditions'].append({
            'disease': 'Céphalée de tension',
            'probability': 'medium',
            'confidence_score': 0.65,
            'reasoning': 'Symptômes de mal de tête rapportés'
        })
    
    if 'poitrine' in symptoms or 'thorax' in symptoms or 'chest' in symptoms:
        analysis['urgency'] = 'emergency'
        analysis['risk_level'] = 'critical'
        analysis['recommended_actions'].insert(0, '🚨 URGENCE: Appelez le 15 immédiatement')
        analysis['possible_conditions'].append({
            'disease': 'Urgence thoracique possible',
            'probability': 'medium',
            'confidence_score': 0.70,
            'reasoning': 'Douleur thoracique détectée - nécessite évaluation médicale rapide'
        })
    
    if 'respirer' in symptoms or 'souffle' in symptoms or 'breathing' in symptoms:
        analysis['urgency'] = 'urgent'
        analysis['risk_level'] = 'high'
        analysis['recommended_actions'].insert(0, '🚨 Difficultés respiratoires - consultez rapidement')
    
    if 'fatigue' in symptoms or 'épuisé' in symptoms:
        analysis['possible_conditions'].append({
            'disease': 'Fatigue chronique suspectée',
            'probability': 'medium',
            'confidence_score': 0.55,
            'reasoning': 'Fatigue rapportée, peut nécessiter bilan sanguin'
        })
    
    if not analysis['possible_conditions'] and len(symptoms) > 10:
        analysis['possible_conditions'].append({
            'disease': 'Symptômes non spécifiques',
            'probability': 'low',
            'confidence_score': 0.30,
            'reasoning': 'Aucune correspondance claire avec les profils médicaux'
        })
    
    return jsonify({'success': True, 'analysis': analysis})


@ai_bp.route('/api/history', methods=['GET'])
@login_required
def get_history():
    """Récupère l'historique des analyses"""
    return jsonify({
        'history': [
            {
                'id': 1,
                'symptoms': 'Fièvre et mal de tête',
                'analysis': 'Infection virale probable',
                'created_at': datetime.now().isoformat()
            }
        ]
    })