"""
Pinecone vector database client for chunk storage and retrieval
"""

from typing import List, Optional, Dict, Any, Union
import uuid
from functools import lru_cache

from ..config import get_settings
from ..models.schemas import PineconeChunk, RetrievedChunk
from .embeddings import get_embedding_service


class PineconeService:
    """
    Service for interacting with Pinecone vector database.
    Handles upsert, query, and delete operations for document chunks.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self._index = None
        self._client = None
        self.embedding_service = get_embedding_service()
    
    @property
    def client(self):
        """Lazy load Pinecone client"""
        if self._client is None:
            if not self.settings.pinecone_api_key:
                raise ValueError("PINECONE_API_KEY not set in environment")
            
            try:
                from pinecone import Pinecone
                self._client = Pinecone(api_key=self.settings.pinecone_api_key)
            except ImportError:
                raise ImportError(
                    "pinecone is required. Install with: pip install pinecone"
                )
        return self._client
    
    @property
    def index(self):
        """Get Pinecone index using host URL for serverless"""
        if self._index is None:
            from pinecone import Pinecone
            pc = Pinecone(api_key=self.settings.pinecone_api_key)
            
            # Use host URL if provided (recommended for serverless)
            if self.settings.pinecone_host:
                self._index = pc.Index(
                    name=self.settings.pinecone_index_name,
                    host=self.settings.pinecone_host
                )
            else:
                self._index = pc.Index(self.settings.pinecone_index_name)
        return self._index
    
    def upsert_chunks(self, chunks: List[PineconeChunk]) -> Dict[str, Any]:
        """
        Upsert chunks to Pinecone with embeddings.
        
        Args:
            chunks: List of PineconeChunk objects to upsert
            
        Returns:
            Dict with upsert statistics
        """
        if not chunks:
            return {"upserted_count": 0}
        
        # Generate embeddings for chunks without them
        texts = [chunk.text for chunk in chunks]
        embeddings = self.embedding_service.embed_texts(texts)
        
        # Prepare vectors for upsert
        vectors = []
        for chunk, embedding in zip(chunks, embeddings):
            vectors.append({
                "id": chunk.chunk_id,
                "values": embedding,
                "metadata": {
                    "text": chunk.text[:1000],  # Truncate for metadata limits
                    "source_file": chunk.source_file,
                    "page_range": chunk.page_range or "",
                    "bib_id": chunk.bib_id or ""
                }
            })
        
        # Upsert in batches
        batch_size = 100
        total_upserted = 0
        
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            result = self.index.upsert(vectors=batch)
            total_upserted += result.upserted_count
        
        return {"upserted_count": total_upserted}
    
    def query(
        self,
        query_text: str,
        top_k: int = 40,
        filter_dict: Optional[Dict[str, Any]] = None,
        min_score: float = 0.0
    ) -> List[RetrievedChunk]:
        """
        Query Pinecone for similar chunks.
        
        Args:
            query_text: Query text to embed and search
            top_k: Number of results to return
            filter_dict: Optional metadata filter
            min_score: Minimum similarity score threshold
            
        Returns:
            List of RetrievedChunk objects sorted by score
        """
        # Embed query
        query_embedding = self.embedding_service.embed_query(query_text)
        
        # Query Pinecone
        query_params = {
            "vector": query_embedding,
            "top_k": top_k,
            "include_metadata": True
        }
        
        if filter_dict:
            query_params["filter"] = filter_dict
        
        results = self.index.query(**query_params)
        
        # Convert to RetrievedChunk objects
        chunks = []
        for match in results.matches:
            if match.score >= min_score:
                metadata = match.metadata or {}
                chunks.append(RetrievedChunk(
                    chunk_id=match.id,
                    text=metadata.get("text", ""),
                    source_file=metadata.get("source_file", ""),
                    page_range=metadata.get("page_range") or None,
                    bib_id=metadata.get("bib_id") or None,
                    cosine_score=match.score,
                    snippet=metadata.get("text", "")[:200]  # First 200 chars as snippet
                ))
        
        return chunks
    
    def delete_by_source(self, source_file: str) -> Dict[str, Any]:
        """
        Delete all chunks from a specific source file.
        
        Args:
            source_file: Source filename to delete chunks for
            
        Returns:
            Dict with deletion status
        """
        # Note: This requires listing and deleting by IDs
        # as Pinecone doesn't support delete by metadata filter directly
        # For now, we use best-effort deletion
        try:
            self.index.delete(
                filter={"source_file": {"$eq": source_file}}
            )
            return {"status": "deleted", "source_file": source_file}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def delete_by_ids(self, chunk_ids: List[str]) -> Dict[str, Any]:
        """Delete chunks by their IDs"""
        if not chunk_ids:
            return {"deleted_count": 0}
        
        self.index.delete(ids=chunk_ids)
        return {"deleted_count": len(chunk_ids)}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            stats = self.index.describe_index_stats()
            # Properly serialize namespace stats
            namespaces = {}
            if stats.namespaces:
                for ns_name, ns_stats in stats.namespaces.items():
                    namespaces[ns_name] = {
                        "vector_count": getattr(ns_stats, 'vector_count', 0)
                    }
            return {
                "total_vectors": stats.total_vector_count,
                "dimension": stats.dimension,
                "namespaces": namespaces
            }
        except Exception as e:
            return {
                "total_vectors": 0,
                "dimension": 0,
                "namespaces": {},
                "error": str(e)
            }


class MockPineconeService:
    """
    Mock Pinecone service for testing without API access.
    Stores vectors in memory.
    """
    
    def __init__(self):
        self.vectors: Dict[str, Dict[str, Any]] = {}
        self.embedding_service = get_embedding_service()
    
    def upsert_chunks(self, chunks: List[PineconeChunk]) -> Dict[str, Any]:
        """Upsert chunks to in-memory storage"""
        texts = [chunk.text for chunk in chunks]
        embeddings = self.embedding_service.embed_texts(texts)
        
        for chunk, embedding in zip(chunks, embeddings):
            self.vectors[chunk.chunk_id] = {
                "id": chunk.chunk_id,
                "values": embedding,
                "metadata": {
                    "text": chunk.text,
                    "source_file": chunk.source_file,
                    "page_range": chunk.page_range or "",
                    "bib_id": chunk.bib_id or ""
                }
            }
        
        return {"upserted_count": len(chunks)}
    
    def query(
        self,
        query_text: str,
        top_k: int = 40,
        filter_dict: Optional[Dict[str, Any]] = None,
        min_score: float = 0.0
    ) -> List[RetrievedChunk]:
        """Query in-memory vectors"""
        import numpy as np
        
        if not self.vectors:
            return []
        
        query_embedding = np.array(self.embedding_service.embed_query(query_text))
        
        # Calculate cosine similarities
        results = []
        for vec_id, vec_data in self.vectors.items():
            vec = np.array(vec_data["values"])
            # Cosine similarity
            score = float(np.dot(query_embedding, vec) / (np.linalg.norm(query_embedding) * np.linalg.norm(vec)))
            
            if score >= min_score:
                metadata = vec_data["metadata"]
                
                # Apply filter if provided
                if filter_dict:
                    skip = False
                    for key, val in filter_dict.items():
                        if metadata.get(key) != val:
                            skip = True
                            break
                    if skip:
                        continue
                
                results.append((score, vec_id, metadata))
        
        # Sort by score descending
        results.sort(key=lambda x: x[0], reverse=True)
        results = results[:top_k]
        
        return [
            RetrievedChunk(
                chunk_id=r[1],
                text=r[2].get("text", ""),
                source_file=r[2].get("source_file", ""),
                page_range=r[2].get("page_range") or None,
                bib_id=r[2].get("bib_id") or None,
                cosine_score=r[0],
                snippet=r[2].get("text", "")[:200]
            )
            for r in results
        ]
    
    def delete_by_source(self, source_file: str) -> Dict[str, Any]:
        """Delete by source file"""
        to_delete = [
            vid for vid, vdata in self.vectors.items()
            if vdata["metadata"].get("source_file") == source_file
        ]
        for vid in to_delete:
            del self.vectors[vid]
        return {"status": "deleted", "count": len(to_delete)}
    
    def delete_by_ids(self, chunk_ids: List[str]) -> Dict[str, Any]:
        """Delete by IDs"""
        count = 0
        for cid in chunk_ids:
            if cid in self.vectors:
                del self.vectors[cid]
                count += 1
        return {"deleted_count": count}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get mock stats"""
        return {
            "total_vectors": len(self.vectors),
            "dimension": self.embedding_service.dimension if self.vectors else 384,
            "namespaces": {}
        }


# Singleton instance for mock service (persists across requests)
_mock_service_instance: Optional[MockPineconeService] = None


def get_pinecone_service(use_mock: bool = False) -> PineconeService:
    """
    Get Pinecone service instance.
    Uses singleton pattern for MockPineconeService to persist vectors.
    
    Args:
        use_mock: If True, return mock service for testing
    """
    global _mock_service_instance
    
    settings = get_settings()
    
    if use_mock or not settings.pinecone_api_key:
        # Use singleton for mock to persist vectors across requests
        if _mock_service_instance is None:
            _mock_service_instance = MockPineconeService()
            print("[MockPinecone] Created new singleton instance")
        return _mock_service_instance
    
    return PineconeService()
