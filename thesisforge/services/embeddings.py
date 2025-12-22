"""
Embedding service using Sentence Transformers or API-based embeddings
"""

from typing import List, Optional
import numpy as np
from functools import lru_cache

from ..config import get_settings


class EmbeddingService:
    """
    Service for generating text embeddings.
    Supports local sentence-transformers or API-based embeddings.
    """
    
    def __init__(self, model_name: Optional[str] = None):
        self.settings = get_settings()
        self.model_name = model_name or self.settings.embedding_model
        self._model = None
        self._dimension = None
    
    @property
    def model(self):
        """Lazy load the embedding model"""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
                self._dimension = self._model.get_sentence_embedding_dimension()
            except ImportError:
                raise ImportError(
                    "sentence-transformers is required. Install with: pip install sentence-transformers"
                )
        return self._model
    
    @property
    def dimension(self) -> int:
        """Get embedding dimension"""
        if self._dimension is None:
            _ = self.model  # Load model to get dimension
        return self._dimension
    
    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def embed_texts(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not texts:
            return []
        
        embeddings = self.model.encode(
            texts, 
            batch_size=batch_size, 
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 100
        )
        return embeddings.tolist()
    
    def embed_query(self, query: str) -> List[float]:
        """
        Embed a query (same as embed_text, but semantically distinct
        for models that differentiate query vs document embeddings)
        """
        return self.embed_text(query)


@lru_cache()
def get_embedding_service() -> EmbeddingService:
    """Get cached embedding service instance"""
    return EmbeddingService()
