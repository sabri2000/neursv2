# routes/clinical_routes.py - Version complète
from flask import Blueprint, render_template, request, jsonify, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime
import json

clinical_bp = Blueprint('clinical', __name__, url_prefix='/clinical')


@clinical_bp.route('/dashboard')
@login_required
def clinical_dashboard():
    """Dashboard clinique pour médecins et admins"""
    if current_user.role != 'doctor' and current_user.role != 'admin':
        return redirect(url_for('auth.login'))
    return render_template('clinical_dashboard.html')


@clinical_bp.route('/analyze', methods=['POST'])
@login_required
def clinical_analyze():
    """Analyse clinique avancée"""
    data = request.get_json()
    symptoms = data.get('symptoms', '')
    
    if not symptoms:
        return jsonify({'error': 'Symptoms required'}), 400
    
    # Analyse clinique simulée
    analysis = {
        "symptom_analysis": {
            "extracted_symptoms": ["fever", "headache", "fatigue"],
            "normalized_symptoms": ["hyperthermia", "cephalalgia", "asthenia"],
            "key_observations": "Acute febrile illness with systemic symptoms"
        },
        "differential_diagnosis": [
            {
                "condition": "Influenza",
                "probability": "HIGH",
                "confidence_score": 0.82,
                "supporting_evidence": ["Fever present", "Headache reported", "Fatigue reported"],
                "contradicting_evidence": ["No respiratory symptoms"]
            }
        ],
        "risk_assessment": {
            "risk_level": "MEDIUM",
            "reason": "Fever indicates systemic infection requiring monitoring"
        },
        "urgency": "NON-URGENT",
        "recommended_actions": [
            "Monitor temperature every 6 hours",
            "Rest and hydrate",
            "Consult if fever persists >5 days"
        ],
        "missing_information": ["Patient age", "Medical history", "Vaccination status"],
        "clinical_summary": "Patient presents with acute febrile syndrome",
        "warning": "This is not a medical diagnosis. This system is for clinical decision support only."
    }
    
    return jsonify({
        'success': True,
        'analysis': analysis,
        'timestamp': datetime.now().isoformat()
    })