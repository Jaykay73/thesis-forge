"""
Paraphraser Agent - Detects and prevents plagiarism
"""

from typing import Any, Dict, List, Tuple

from .base import BaseAgent
from ..models.schemas import ArtifactType, ChapterOutput, RetrievedChunk
from ..config import get_settings
from ..services.similarity import get_similarity_service
from ..services.llm import get_llm_service


class ParaphraserAgent(BaseAgent):
    """
    Paraphraser Agent: Detects plagiarism and paraphrases problematic text.
    
    Responsibilities:
    - Compute lexical overlap with source chunks
    - Flag text with overlap > 0.4
    - Paraphrase flagged sections
    - Block output if overlap > 0.6 (unless user approves)
    - Log similarity scores
    
    Enforces the PLAGIARISM PREVENTION RULE.
    """
    
    def __init__(self):
        super().__init__("Paraphraser")
        self.settings = get_settings()
        self.similarity_service = get_similarity_service()
        self.llm_service = get_llm_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute plagiarism detection and paraphrasing.
        
        Args:
            input_data: Contains:
                - 'chapter_output': ChapterOutput dict (with text)
                - 'chunks': Original source chunks
                - 'force_approve': Optional, bypass 0.6 block
            
        Returns:
            Dict with plagiarism analysis and potentially paraphrased text
        """
        await self.validate_input(input_data, ["chapter_output", "chunks"])
        
        # Parse inputs
        output_data = input_data["chapter_output"]
        if isinstance(output_data, dict):
            chapter_output = ChapterOutput(**output_data)
        else:
            chapter_output = output_data
        
        self.set_task_id(input_data.get("task_id", self.generate_task_id()))
        
        # Parse chunks
        chunks = []
        for c in input_data["chunks"]:
            if isinstance(c, dict):
                chunks.append(RetrievedChunk(**c))
            else:
                chunks.append(c)
        
        force_approve = input_data.get("force_approve", False)
        
        # Compute plagiarism scores
        source_texts = [c.text for c in chunks]
        max_overlap, chunk_scores = self.similarity_service.compute_plagiarism_score(
            chapter_output.text,
            source_texts
        )
        
        # Map scores to chunk IDs
        plagiarism_scores = {}
        for i, chunk in enumerate(chunks):
            key = f"chunk_{i}"
            if key in chunk_scores:
                plagiarism_scores[chunk.chunk_id] = chunk_scores[key]
        
        # Find matching phrases
        matching_phrases = []
        for chunk in chunks:
            phrases = self.similarity_service.find_matching_phrases(
                chapter_output.text,
                chunk.text,
                min_length=5
            )
            if phrases:
                matching_phrases.extend([
                    {"phrase": p, "source": chunk.chunk_id}
                    for p in phrases
                ])
        
        # Determine action based on overlap
        result_text = chapter_output.text
        action_taken = "none"
        blocked = False
        
        if max_overlap > self.settings.plagiarism_block_threshold and not force_approve:
            # Block output
            blocked = True
            action_taken = "blocked"
            result_text = f"[BLOCKED - POTENTIAL_PLAGIARISM: {max_overlap:.2%} overlap detected. User approval required.]"
        
        elif max_overlap > self.settings.plagiarism_warning_threshold:
            # Paraphrase problematic sections
            result_text = await self._paraphrase_text(
                chapter_output.text,
                matching_phrases,
                chunks
            )
            action_taken = "paraphrased"
        
        # Log artifact
        self.log_and_save(
            artifact_type=ArtifactType.EVALUATION,  # Using evaluation for plagiarism report
            payload={
                "max_overlap": max_overlap,
                "action": action_taken,
                "blocked": blocked,
                "matching_phrases_count": len(matching_phrases),
                "matching_phrases": matching_phrases[:10]  # Limit logged phrases
            },
            plagiarism_scores=plagiarism_scores,
            retrieved_chunk_ids=[c.chunk_id for c in chunks],
            generated_text=result_text if not blocked else None
        )
        
        return {
            "status": "blocked" if blocked else "success",
            "max_overlap": max_overlap,
            "chunk_scores": plagiarism_scores,
            "matching_phrases": matching_phrases,
            "action_taken": action_taken,
            "original_text": chapter_output.text if action_taken == "paraphrased" else None,
            "result_text": result_text,
            "requires_approval": blocked,
            "plagiarism_score": max_overlap
        }
    
    async def _paraphrase_text(
        self,
        text: str,
        matching_phrases: List[Dict[str, str]],
        chunks: List[RetrievedChunk]
    ) -> str:
        """Paraphrase sections with high overlap"""
        if not matching_phrases:
            return text
        
        # Get unique phrases to paraphrase
        phrases_to_fix = list(set(p["phrase"] for p in matching_phrases))
        
        # Limit paraphrasing to avoid too many LLM calls
        phrases_to_fix = phrases_to_fix[:10]
        
        result = text
        
        for phrase in phrases_to_fix:
            if phrase not in result:
                continue
            
            # Get paraphrased version
            paraphrased = await self._paraphrase_phrase(phrase)
            
            if paraphrased and paraphrased != phrase:
                result = result.replace(phrase, paraphrased)
        
        return result
    
    async def _paraphrase_phrase(self, phrase: str) -> str:
        """Paraphrase a single phrase"""
        prompt = f"""Paraphrase the following academic text while preserving its meaning.
Use different words and sentence structure. Maintain formal academic tone.

Original: {phrase}

Paraphrased:"""
        
        try:
            result = await self.llm_service.generate(
                prompt=prompt,
                system_prompt="You are an academic writing assistant. Paraphrase while maintaining accuracy.",
                max_tokens=len(phrase.split()) * 3,
                temperature=0.6
            )
            
            paraphrased = result.strip()
            
            # Verify the paraphrase is different enough
            if paraphrased:
                overlap = self.similarity_service.lexical_overlap(phrase, paraphrased)
                if overlap < 0.3:  # Ensure sufficient difference
                    return paraphrased
            
            return phrase  # Return original if paraphrase failed
            
        except Exception:
            return phrase
    
    async def check_plagiarism(
        self,
        text: str,
        source_texts: List[str]
    ) -> Dict[str, Any]:
        """
        Quick plagiarism check without full agent execution.
        Useful for real-time checking.
        """
        max_overlap, chunk_scores = self.similarity_service.compute_plagiarism_score(
            text, source_texts
        )
        
        is_problematic = max_overlap > self.settings.plagiarism_warning_threshold
        is_blocked = max_overlap > self.settings.plagiarism_block_threshold
        
        return {
            "max_overlap": max_overlap,
            "is_problematic": is_problematic,
            "is_blocked": is_blocked,
            "scores": chunk_scores
        }
