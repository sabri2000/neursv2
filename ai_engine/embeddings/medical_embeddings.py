# =====================================================
# ai_engine/embeddings/medical_embeddings.py
# =====================================================
from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)

class MedicalEmbeddings:
    """
    Medical-grade embedding model for symptom and document vectorization
    Converts medical text into semantic vectors for similarity search
    """
    
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        """
        Initialize embedding model
        all-MiniLM-L6-v2: 384 dimensions, fast, good medical semantic understanding
        """
        self.model = SentenceTransformer(model_name)
        self.dimension = 384
        logger.info(f"✅ Medical embedding model loaded: {model_name}")
    
    def embed_text(self, text: str) -> np.ndarray:
        """Convert single text to embedding vector"""
        embedding = self.model.encode(text, normalize_embeddings=True)
        return embedding
    
    def embed_symptoms(self, symptoms: Dict) -> np.ndarray:
        """Convert structured symptoms to searchable embedding"""
        query_text = self._format_symptoms_query(symptoms)
        return self.embed_text(query_text)
    
    def _format_symptoms_query(self, symptoms: Dict) -> str:
        """Format symptoms for optimal retrieval"""
        parts = []
        if symptoms.get('symptoms'):
            parts.append(f"Symptoms: {', '.join(symptoms['symptoms'])}")
        if symptoms.get('duration'):
            parts.append(f"Duration: {symptoms['duration']}")
        if symptoms.get('severity'):
            parts.append(f"Severity: {symptoms['severity']}/10")
        return " | ".join(parts)
    
    def embed_batch(self, texts: List[str]) -> np.ndarray:
        """Batch encoding for efficiency"""
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
    
    def compute_similarity(self, query_embedding: np.ndarray, doc_embeddings: np.ndarray) -> np.ndarray:
        """Cosine similarity between query and documents"""
        return np.dot(doc_embeddings, query_embedding)

embeddings_model = MedicalEmbeddings()