# =====================================================
# ai_engine/rag_pipeline/retriever.py
# =====================================================
from typing import List, Dict, Optional
from ..embeddings.medical_embeddings import embeddings_model
from ..vector_store.chroma_store import vector_store
import json
import logging

logger = logging.getLogger(__name__)

class MedicalRetriever:
    """
    Retrieves relevant medical context for symptom analysis
    Uses semantic search to find most relevant diseases
    """
    
    def __init__(self, top_k: int = 5, similarity_threshold: float = 0.6):
        self.top_k = top_k
        self.similarity_threshold = similarity_threshold
    
    def retrieve_for_symptoms(self, symptoms_text: str,
                               structured_symptoms: Optional[Dict] = None) -> List[Dict]:
        """Retrieve relevant medical documents based on symptom description"""
        query_embedding = embeddings_model.embed_text(symptoms_text).tolist()
        results = vector_store.search_similar(query_embedding, top_k=self.top_k)
        
        # Filter by similarity threshold
        filtered_results = [
            doc for doc in results
            if doc.get('similarity_score', 0) >= self.similarity_threshold
        ]
        
        logger.info(f"Retrieved {len(filtered_results)} relevant documents")
        return filtered_results
    
    def format_retrieved_context(self, retrieved_docs: List[Dict]) -> str:
        """Format retrieved documents for LLM context injection"""
        if not retrieved_docs:
            return "No relevant medical documents found."
        
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            context_parts.append(f"""
[DOCUMENT {i}]
Relevance Score: {doc.get('similarity_score', 0):.2f}
Content:
{doc.get('content', 'No content')}

Metadata:
{json.dumps(doc.get('metadata', {}), indent=2)}
""")
        return "\n---\n".join(context_parts)

retriever = MedicalRetriever(top_k=5, similarity_threshold=0.55)