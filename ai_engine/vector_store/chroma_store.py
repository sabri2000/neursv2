# =====================================================
# ai_engine/vector_store/chroma_store.py
# =====================================================
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional
import uuid
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class MedicalVectorStore:
    """
    ChromaDB-based vector store for medical knowledge
    Stores disease protocols, symptoms, treatments as searchable vectors
    """
    
    def __init__(self, persist_directory: str = "./ai_engine/vector_store"):
        self.client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory=persist_directory,
            anonymized_telemetry=False
        ))
        
        self.collection = self.client.get_or_create_collection(
            name="medical_knowledge",
            metadata={"hnsw:space": "cosine"}
        )
        
        logger.info("✅ Medical vector store initialized")
    
    def add_document(self, text: str, metadata: Dict, embedding: List[float]):
        """Add a medical document to the vector store"""
        doc_id = str(uuid.uuid4())
        self.collection.add(
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata],
            ids=[doc_id]
        )
        return doc_id
    
    def add_documents(self, documents: List[Dict], embeddings: List[List[float]]):
        """Add multiple documents to the vector store"""
        ids = [str(uuid.uuid4()) for _ in documents]
        self.collection.add(
            embeddings=embeddings,
            documents=[doc['text'] for doc in documents],
            metadatas=[doc.get('metadata', {}) for doc in documents],
            ids=ids
        )
        logger.info(f"✅ {len(documents)} documents added to vector store")
    
    def search_similar(self, query_embedding: List[float], top_k: int = 5,
                       filter_urgency: Optional[str] = None) -> List[Dict]:
        """Search for most relevant medical documents"""
        where_filter = None
        if filter_urgency:
            where_filter = {"urgency": filter_urgency}
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter
        )
        
        documents = []
        if results['documents'] and results['documents'][0]:
            for i, doc in enumerate(results['documents'][0]):
                documents.append({
                    'content': doc,
                    'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                    'similarity_score': 1 - results['distances'][0][i] if results['distances'] else 0,
                    'id': results['ids'][0][i] if results['ids'] else None
                })
        return documents
    
    def get_collection_stats(self) -> Dict:
        """Get vector store statistics"""
        return {
            'total_documents': self.collection.count(),
            'collection_name': self.collection.name,
            'embedding_dimension': 384
        }

vector_store = MedicalVectorStore()