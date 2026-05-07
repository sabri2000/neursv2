# =====================================================
# ai_engine/rag_pipeline/__init__.py
# =====================================================
from .retriever import retriever
from .medical_llm import medical_llm

class RAGPipeline:
    """Complete RAG pipeline for medical symptom analysis"""
    
    def __init__(self):
        self.retriever = retriever
        self.llm = medical_llm
    
    def analyze_symptoms(self, symptoms_text: str, patient_info: dict = None) -> dict:
        """Complete RAG analysis pipeline"""
        # Retrieve relevant medical context
        retrieved_docs = self.retriever.retrieve_for_symptoms(symptoms_text)
        retrieved_context = self.retriever.format_retrieved_context(retrieved_docs)
        
        # Generate LLM analysis
        analysis = self.llm.generate_analysis(symptoms_text, retrieved_context, patient_info)
        
        # Add RAG metadata
        analysis['rag_metadata'] = {
            'documents_retrieved': len(retrieved_docs),
            'top_similarity': retrieved_docs[0]['similarity_score'] if retrieved_docs else 0
        }
        
        return analysis

rag_pipeline = RAGPipeline()