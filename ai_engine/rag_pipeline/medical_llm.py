# =====================================================
# ai_engine/rag_pipeline/medical_llm.py
# =====================================================
import json
import os
from typing import Dict, List, Optional
import logging
from ..prompts.medical_prompts import NEUROSECURE_RAG_PROMPT_V2

logger = logging.getLogger(__name__)

class MedicalLLM:
    """
    LLM-based medical reasoning using RAG context
    Generates structured, grounded medical analysis
    """
    
    def __init__(self, use_openai: bool = False):
        self.use_openai = use_openai
        self.system_prompt = NEUROSECURE_RAG_PROMPT_V2
        
        if use_openai:
            import openai
            openai.api_key = os.environ.get('OPENAI_API_KEY', '')
            self.openai = openai
            logger.info("✅ OpenAI initialized")
        else:
            logger.info("✅ Medical LLM in simulation mode")
    
    def generate_analysis(self, symptoms_text: str,
                          retrieved_context: str,
                          patient_info: Optional[Dict] = None) -> Dict:
        """Generate structured medical analysis using RAG context"""
        
        patient_context = ""
        if patient_info:
            patient_context = f"""
PATIENT INFORMATION:
- Age: {patient_info.get('age', 'Unknown')}
- Gender: {patient_info.get('gender', 'Unknown')}
- Medical History: {patient_info.get('history', 'None reported')}
"""
        
        user_prompt = f"""
RETRIEVED MEDICAL CONTEXT (USE ONLY THIS):
{retrieved_context}

{patient_context}
PATIENT SYMPTOMS:
{symptoms_text}

Generate clinical analysis following the rules above. Return ONLY valid JSON.
"""
        
        if self.use_openai:
            return self._call_openai(user_prompt)
        else:
            return self._simulate_analysis(symptoms_text, retrieved_context)
    
    def _call_openai(self, user_prompt: str) -> Dict:
        """Call OpenAI API for real LLM analysis"""
        try:
            response = self.openai.ChatCompletion.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            return self._get_error_analysis(str(e))
    
    def _simulate_analysis(self, symptoms: str, context: str) -> Dict:
        """Simulate analysis for demo (replace with real LLM in production)"""
        symptoms_lower = symptoms.lower()
        
        possible_conditions = []
        risk_level = "LOW"
        urgency = "NON-URGENT"
        
        # Emergency detection
        if 'chest' in symptoms_lower or 'poitrine' in symptoms_lower:
            risk_level = "CRITICAL"
            urgency = "EMERGENCY"
            possible_conditions.append({
                "condition": "Possible Cardiac Event",
                "probability": "MEDIUM",
                "confidence_score": 0.65,
                "supporting_evidence": ["Chest pain detected in symptoms"],
                "contradicting_evidence": []
            })
        elif 'breathing' in symptoms_lower or 'respirer' in symptoms_lower:
            risk_level = "HIGH"
            urgency = "URGENT"
            possible_conditions.append({
                "condition": "Respiratory Distress",
                "probability": "HIGH",
                "confidence_score": 0.75,
                "supporting_evidence": ["Breathing difficulty reported"],
                "contradicting_evidence": []
            })
        elif 'fever' in symptoms_lower or 'fièvre' in symptoms_lower:
            risk_level = "MEDIUM"
            possible_conditions.append({
                "condition": "Viral Infection",
                "probability": "HIGH",
                "confidence_score": 0.78,
                "supporting_evidence": ["Fever detected in symptoms"],
                "contradicting_evidence": []
            })
        elif 'headache' in symptoms_lower or 'tête' in symptoms_lower:
            possible_conditions.append({
                "condition": "Tension Headache",
                "probability": "MEDIUM",
                "confidence_score": 0.65,
                "supporting_evidence": ["Headache reported"],
                "contradicting_evidence": []
            })
        
        return {
            "symptom_analysis": {
                "extracted_symptoms": self._extract_symptoms(symptoms),
                "normalized_symptoms": [],
                "key_observations": f"Analysis based on: {symptoms[:100]}"
            },
            "differential_diagnosis": possible_conditions,
            "risk_assessment": {
                "risk_level": risk_level,
                "reason": f"Based on symptom severity and pattern matching"
            },
            "urgency": urgency,
            "recommended_actions": self._get_recommendations(urgency, risk_level),
            "missing_information": ["Age", "Medical history", "Duration of symptoms"],
            "clinical_summary": f"Patient presents with: {symptoms[:150]}",
            "warning": "⚠️ This is an AI-assisted preliminary analysis, NOT a medical diagnosis. Always consult a qualified healthcare provider."
        }
    
    def _extract_symptoms(self, text: str) -> List[str]:
        symptoms_keywords = ['fever', 'headache', 'fatigue', 'cough', 'nausea', 
                            'vomiting', 'diarrhea', 'chest pain', 'breathing']
        found = []
        text_lower = text.lower()
        for keyword in symptoms_keywords:
            if keyword in text_lower:
                found.append(keyword)
        return found if found else ["unspecified symptoms"]
    
    def _get_recommendations(self, urgency: str, risk_level: str) -> List[str]:
        if urgency == "EMERGENCY":
            return ["🚨 CALL EMERGENCY SERVICES IMMEDIATELY", "Do not drive yourself", "Stay calm and wait for help"]
        elif urgency == "URGENT":
            return ["Consult a doctor within 24 hours", "Monitor symptoms closely", "Rest and hydrate"]
        else:
            return ["Rest and stay hydrated", "Monitor symptoms for 24-48 hours", "Consult doctor if symptoms worsen"]
    
    def _get_error_analysis(self, error_msg: str) -> Dict:
        return {
            "symptom_analysis": {"extracted_symptoms": [], "normalized_symptoms": [], "key_observations": f"Error: {error_msg}"},
            "differential_diagnosis": [],
            "risk_assessment": {"risk_level": "UNKNOWN", "reason": "Analysis failed"},
            "urgency": "UNKNOWN",
            "recommended_actions": ["Please try again", "Consult a doctor directly"],
            "missing_information": [],
            "clinical_summary": "Analysis failed due to technical error",
            "warning": "System error. Please consult a healthcare provider."
        }

medical_llm = MedicalLLM(use_openai=False)