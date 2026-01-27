"""
CitationVerifier Agent - Validates claims against source chunks
"""

from typing import Any, Dict, List, Tuple, Optional
import re

from .base import BaseAgent
from ..models.schemas import (
    ArtifactType,
    VerificationResult,
    VerificationStatus,
    ChapterOutput,
    RetrievedChunk
)
from ..config import get_settings
from ..services.similarity import get_similarity_service
from ..services.pinecone_client import get_pinecone_service


class CitationVerifierAgent(BaseAgent):
    """
    CitationVerifier Agent: Validates every factual claim against sources.
    
    Responsibilities:
    - Extract claims from generated text
    - Find supporting chunks for each claim
    - Compute semantic similarity
    - Mark claims as VERIFIED (≥0.75), PROBABLE (0.5-0.75), or UNVERIFIED (<0.5)
    - Annotate text with [UNVERIFIED] markers
    
    Enforces the CLAIM VERIFICATION RULE.
    """
    
    def __init__(self):
        super().__init__("CitationVerifier")
        self.settings = get_settings()
        self.similarity_service = get_similarity_service()
        self.pinecone_service = get_pinecone_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute claim verification on generated text.
        
        Args:
            input_data: Contains:
                - 'chapter_output': ChapterOutput dict
                - 'chunks': Original retrieved chunks
            
        Returns:
            Dict with verification results and annotated text
        """
        await self.validate_input(input_data, ["chapter_output"])
        
        # Parse chapter output
        output_data = input_data["chapter_output"]
        if isinstance(output_data, dict):
            chapter_output = ChapterOutput(**output_data)
        else:
            chapter_output = output_data
        
        self.set_task_id(input_data.get("task_id", self.generate_task_id()))
        
        # Parse chunks if provided
        chunks = []
        if "chunks" in input_data:
            for c in input_data["chunks"]:
                if isinstance(c, dict):
                    chunks.append(RetrievedChunk(**c))
                else:
                    chunks.append(c)
        
        # Extract claims from text
        claims = self._extract_claims(chapter_output.text)
        
        # Get chunk texts for verification
        chunk_texts = [c.text for c in chunks] if chunks else []
        chunk_ids = [c.chunk_id for c in chunks] if chunks else []
        
        # Verify each claim
        verification_results = []
        
        for claim in claims:
            result = await self._verify_claim(claim, chunk_texts, chunk_ids)
            verification_results.append(result)
        
        # Calculate statistics
        verified_count = sum(1 for r in verification_results if r.status == VerificationStatus.VERIFIED)
        probable_count = sum(1 for r in verification_results if r.status == VerificationStatus.PROBABLE)
        unverified_count = sum(1 for r in verification_results if r.status == VerificationStatus.UNVERIFIED)
        
        # Remove unverified claims from text (returns filtered text and count)
        annotated_text, removed_count = self._filter_unverified_text(chapter_output.text, verification_results)
        
        # Log artifact
        self.log_and_save(
            artifact_type=ArtifactType.VERIFICATION,
            payload={
                "total_claims": len(claims),
                "verified": verified_count,
                "probable": probable_count,
                "unverified": unverified_count,
                "removed_hallucinations": removed_count,
                "claims": [{"claim": c, "status": v.status.value, "similarity": v.similarity} 
                          for c, v in zip(claims, verification_results)]
            },
            verification_results=verification_results,
            retrieved_chunk_ids=chunk_ids,
            generated_text=annotated_text
        )
        
        return {
            "status": "success",
            "verification_results": [vr.model_dump() for vr in verification_results],
            "annotated_text": annotated_text,
            "statistics": {
                "total_claims": len(claims),
                "verified": verified_count,
                "probable": probable_count,
                "unverified": unverified_count,
                "removed_hallucinations": removed_count,
                "verified_percent": (verified_count / len(claims) * 100) if claims else 100
            },
            "has_unverified": unverified_count > 0
        }
    
    def _extract_claims(self, text: str) -> List[str]:
        """
        Extract factual claims from text.
        A claim is typically a sentence making a factual assertion.
        """
        # Split into sentences
        sentences = self._split_sentences(text)
        
        claims = []
        for sentence in sentences:
            # Skip very short sentences
            if len(sentence.split()) < 5:
                continue
            
            # Skip questions
            if sentence.strip().endswith('?'):
                continue
            
            # Skip purely transitional sentences
            transitional_starters = [
                'however', 'therefore', 'in conclusion', 'furthermore',
                'additionally', 'moreover', 'in summary', 'finally'
            ]
            lower_sent = sentence.lower().strip()
            
            # Check for factual indicators
            factual_indicators = [
                'research', 'study', 'found', 'showed', 'demonstrated',
                'indicates', 'suggests', 'according', 'evidence',
                'data', 'results', 'significant', 'percent', '%'
            ]
            
            # Include sentences with factual indicators or citations
            has_citation = bool(re.search(r'\([^)]+\)', sentence))
            has_factual = any(ind in lower_sent for ind in factual_indicators)
            
            if has_citation or has_factual:
                claims.append(sentence.strip())
        
        return claims
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences"""
        # Handle common abbreviations
        text = re.sub(r'(\b(?:Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Jr|Sr|vs|etc|e\.g|i\.e|et al))\.', r'\1<DOT>', text)
        
        # Split on sentence boundaries
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        # Restore abbreviations
        sentences = [s.replace('<DOT>', '.') for s in sentences]
        
        return [s.strip() for s in sentences if s.strip()]
    
    async def _verify_claim(
        self,
        claim: str,
        chunk_texts: List[str],
        chunk_ids: List[str]
    ) -> VerificationResult:
        """Verify a single claim against source chunks"""
        
        if not chunk_texts:
            # No sources to verify against - try retrieving
            retrieved = self.pinecone_service.query(claim, top_k=5, min_score=0.5)
            if retrieved:
                chunk_texts = [c.text for c in retrieved]
                chunk_ids = [c.chunk_id for c in retrieved]
        
        if not chunk_texts:
            return VerificationResult(
                claim=claim,
                chunk_id=None,
                similarity=0.0,
                status=VerificationStatus.UNVERIFIED,
                source_snippet=None
            )
        
        # Find best matching chunk
        is_verified, max_sim, best_idx = self.similarity_service.verify_claim(
            claim=claim,
            source_chunks=chunk_texts,
            threshold=self.settings.verification_threshold
        )
        
        # Determine status
        if max_sim >= self.settings.verification_threshold:
            status = VerificationStatus.VERIFIED
        elif max_sim >= 0.5:
            status = VerificationStatus.PROBABLE
        else:
            status = VerificationStatus.UNVERIFIED
        
        best_chunk_id = chunk_ids[best_idx] if best_idx >= 0 and best_idx < len(chunk_ids) else None
        source_snippet = chunk_texts[best_idx][:200] if best_idx >= 0 and best_idx < len(chunk_texts) else None
        
        return VerificationResult(
            claim=claim,
            chunk_id=best_chunk_id,
            similarity=max_sim,
            status=status,
            source_snippet=source_snippet
        )
    
    def _filter_unverified_text(
        self,
        text: str,
        verification_results: List[VerificationResult]
    ) -> Tuple[str, int]:
        """Remove unverified claims from text to prevent hallucinations.
        
        Returns:
            Tuple of (filtered_text, removed_count)
        """
        # Split into sentences for processing
        sentences = self._split_sentences(text)
        
        # Build set of unverified claims for quick lookup
        unverified_claims = {
            result.claim.strip() 
            for result in verification_results 
            if result.status == VerificationStatus.UNVERIFIED
        }
        
        # Also collect low-confidence probable claims (similarity < 0.6)
        low_confidence_claims = {
            result.claim.strip()
            for result in verification_results
            if result.status == VerificationStatus.PROBABLE and result.similarity < 0.6
        }
        
        # Filter out problematic sentences
        filtered_sentences = []
        removed_count = 0
        
        for sentence in sentences:
            sentence_clean = sentence.strip()
            
            # Check if this sentence is an unverified claim
            is_unverified = any(
                claim in sentence_clean or sentence_clean in claim
                for claim in unverified_claims
            )
            
            # Check if this is a low-confidence claim
            is_low_confidence = any(
                claim in sentence_clean or sentence_clean in claim
                for claim in low_confidence_claims
            )
            
            if is_unverified or is_low_confidence:
                removed_count += 1
                # Skip this sentence entirely - it's a hallucination
                continue
            
            filtered_sentences.append(sentence_clean)
        
        # Reconstruct text
        filtered_text = " ".join(filtered_sentences)
        
        # Log what was removed
        if removed_count > 0:
            print(f"[VERIFIER] Removed {removed_count} unverified/low-confidence sentences to prevent hallucinations")
        
        return filtered_text, removed_count
    
    async def verify_single_claim(
        self,
        claim: str,
        source_chunks: Optional[List[str]] = None
    ) -> VerificationResult:
        """
        Verify a single claim (standalone method).
        Used for incremental verification.
        """
        chunk_texts = source_chunks or []
        chunk_ids = [f"chunk_{i}" for i in range(len(chunk_texts))]
        
        return await self._verify_claim(claim, chunk_texts, chunk_ids)
