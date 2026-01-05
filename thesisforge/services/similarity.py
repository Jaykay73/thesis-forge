"""
Similarity computation service for verification and plagiarism detection
"""

from typing import List, Tuple, Dict, Any
import re
from collections import Counter

import numpy as np

from .embeddings import get_embedding_service


class SimilarityService:
    """
    Service for computing various similarity metrics between texts.
    Used for claim verification and plagiarism detection.
    """
    
    def __init__(self):
        self.embedding_service = get_embedding_service()
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Compute cosine similarity between two vectors"""
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        
        dot_product = np.dot(v1, v2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(dot_product / (norm1 * norm2))
    
    def semantic_similarity(self, text1: str, text2: str) -> float:
        """
        Compute semantic similarity between two texts using embeddings.
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Cosine similarity score between 0 and 1
        """
        emb1 = self.embedding_service.embed_text(text1)
        emb2 = self.embedding_service.embed_text(text2)
        return self.cosine_similarity(emb1, emb2)
    
    def lexical_overlap(self, text1: str, text2: str, n: int = 3) -> float:
        """
        Compute lexical overlap using n-gram Jaccard similarity.
        Used for plagiarism detection.
        
        Args:
            text1: Generated text
            text2: Source text
            n: N-gram size (default 3 for trigrams)
            
        Returns:
            Overlap score between 0 and 1
        """
        # Tokenize and normalize
        tokens1 = self._tokenize(text1)
        tokens2 = self._tokenize(text2)
        
        if len(tokens1) < n or len(tokens2) < n:
            return 0.0
        
        # Generate n-grams
        ngrams1 = set(self._get_ngrams(tokens1, n))
        ngrams2 = set(self._get_ngrams(tokens2, n))
        
        if not ngrams1 or not ngrams2:
            return 0.0
        
        # Jaccard similarity
        intersection = len(ngrams1 & ngrams2)
        union = len(ngrams1 | ngrams2)
        
        return intersection / union if union > 0 else 0.0
    
    def find_matching_phrases(
        self,
        generated: str,
        source: str,
        min_length: int = 5
    ) -> List[str]:
        """
        Find matching phrases between generated and source text.
        
        Args:
            generated: Generated text
            source: Source text to check against
            min_length: Minimum phrase length in words
            
        Returns:
            List of matching phrases
        """
        gen_tokens = self._tokenize(generated)
        src_tokens = self._tokenize(source)
        src_text = ' '.join(src_tokens)
        
        matches = []
        
        # Check for matching sequences of various lengths
        for length in range(min_length, min(len(gen_tokens), 15) + 1):
            for i in range(len(gen_tokens) - length + 1):
                phrase = ' '.join(gen_tokens[i:i + length])
                if phrase in src_text:
                    # Check if this phrase is already covered by a longer match
                    is_subset = any(phrase in m for m in matches)
                    if not is_subset:
                        matches.append(phrase)
        
        return matches
    
    def compute_plagiarism_score(
        self,
        generated_text: str,
        source_chunks: List[str]
    ) -> Tuple[float, Dict[str, float]]:
        """
        Compute overall plagiarism score against multiple source chunks.
        
        Args:
            generated_text: Text to check
            source_chunks: List of source chunk texts
            
        Returns:
            Tuple of (max_overlap_score, {chunk_idx: overlap_score})
        """
        if not source_chunks:
            return 0.0, {}
        
        scores = {}
        max_score = 0.0
        
        for i, chunk in enumerate(source_chunks):
            score = self.lexical_overlap(generated_text, chunk)
            scores[f"chunk_{i}"] = score
            max_score = max(max_score, score)
        
        return max_score, scores
    
    def verify_claim(
        self,
        claim: str,
        source_chunks: List[str],
        threshold: float = 0.75
    ) -> Tuple[bool, float, int]:
        """
        Verify a claim against source chunks using semantic similarity.
        
        Args:
            claim: The claim to verify
            source_chunks: List of source texts
            threshold: Minimum similarity for verification
            
        Returns:
            Tuple of (is_verified, max_similarity, best_chunk_index)
        """
        if not source_chunks:
            return False, 0.0, -1
        
        claim_embedding = self.embedding_service.embed_text(claim)
        chunk_embeddings = self.embedding_service.embed_texts(source_chunks)
        
        max_sim = 0.0
        best_idx = -1
        
        for i, chunk_emb in enumerate(chunk_embeddings):
            sim = self.cosine_similarity(claim_embedding, chunk_emb)
            if sim > max_sim:
                max_sim = sim
                best_idx = i
        
        return max_sim >= threshold, max_sim, best_idx
    
    def batch_verify_claims(
        self,
        claims: List[str],
        source_chunks: List[str],
        threshold: float = 0.75
    ) -> List[Dict[str, Any]]:
        """
        Verify multiple claims efficiently.
        
        Args:
            claims: List of claims to verify
            source_chunks: List of source texts
            threshold: Minimum similarity threshold
            
        Returns:
            List of verification results
        """
        if not claims or not source_chunks:
            return []
        
        # Batch embed all texts
        claim_embeddings = self.embedding_service.embed_texts(claims)
        chunk_embeddings = self.embedding_service.embed_texts(source_chunks)
        
        results = []
        
        for i, claim_emb in enumerate(claim_embeddings):
            max_sim = 0.0
            best_idx = -1
            
            for j, chunk_emb in enumerate(chunk_embeddings):
                sim = self.cosine_similarity(claim_emb, chunk_emb)
                if sim > max_sim:
                    max_sim = sim
                    best_idx = j
            
            results.append({
                "claim": claims[i],
                "verified": max_sim >= threshold,
                "similarity": max_sim,
                "best_chunk_idx": best_idx,
                "best_chunk": source_chunks[best_idx] if best_idx >= 0 else None
            })
        
        return results
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenize and normalize text"""
        # Lowercase and remove punctuation
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        # Split and filter empty
        tokens = [t for t in text.split() if t]
        return tokens
    
    def _get_ngrams(self, tokens: List[str], n: int) -> List[Tuple[str, ...]]:
        """Generate n-grams from token list"""
        return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def get_similarity_service() -> SimilarityService:
    """Get similarity service instance"""
    return SimilarityService()
