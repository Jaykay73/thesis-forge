"""
Evaluator Agent - Computes quality metrics for generated thesis content
"""

from typing import Any, Dict, List
import re

from .base import BaseAgent
from ..models.schemas import (
    ArtifactType,
    EvaluationReport,
    ChapterOutput,
    VerificationResult,
    VerificationStatus
)
from ..config import get_settings
from ..services.similarity import get_similarity_service


class EvaluatorAgent(BaseAgent):
    """
    Evaluator Agent: Computes research quality metrics.
    
    Responsibilities:
    - Compute Flesch readability score
    - Compute embedding coherence (semantic flow)
    - Calculate % verified claims
    - Summarize plagiarism scores
    - Generate improvement suggestions
    
    Produces final quality report.
    """
    
    def __init__(self):
        super().__init__("Evaluator")
        self.settings = get_settings()
        self.similarity_service = get_similarity_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute evaluation on generated chapter content.
        
        Args:
            input_data: Contains:
                - 'chapter_output': ChapterOutput dict
                - 'verification_results': List of VerificationResult
                - 'plagiarism_score': Overall plagiarism score
                - 'chunks': Original source chunks (optional)
            
        Returns:
            Dict with EvaluationReport
        """
        await self.validate_input(input_data, ["chapter_output"])
        
        # Parse chapter output
        output_data = input_data["chapter_output"]
        if isinstance(output_data, dict):
            chapter_output = ChapterOutput(**output_data)
        else:
            chapter_output = output_data
        
        self.set_task_id(input_data.get("task_id", self.generate_task_id()))
        
        # Parse verification results
        verification_results = []
        if "verification_results" in input_data:
            for vr in input_data["verification_results"]:
                if isinstance(vr, dict):
                    verification_results.append(VerificationResult(**vr))
                else:
                    verification_results.append(vr)
        
        # Get plagiarism score
        plagiarism_score = input_data.get("plagiarism_score", 0.0)
        
        # Compute metrics
        readability = self._compute_readability(chapter_output.text)
        coherence = await self._compute_coherence(chapter_output.text)
        verification_stats = self._compute_verification_stats(verification_results)
        
        # Generate improvement suggestions
        suggestions = self._generate_suggestions(
            readability=readability,
            coherence=coherence,
            verification_stats=verification_stats,
            plagiarism_score=plagiarism_score,
            word_count=chapter_output.word_count
        )
        
        # Create report
        report = EvaluationReport(
            readability_score=readability,
            coherence_score=coherence,
            verified_claims_percent=verification_stats["verified_percent"],
            plagiarism_score=plagiarism_score,
            total_claims=verification_stats["total"],
            verified_claims=verification_stats["verified"],
            unverified_claims=verification_stats["unverified"],
            improvement_suggestions=suggestions
        )
        
        # Log artifact
        self.log_and_save(
            artifact_type=ArtifactType.EVALUATION,
            payload={
                "readability_score": readability,
                "coherence_score": coherence,
                "verification_stats": verification_stats,
                "plagiarism_score": plagiarism_score,
                "word_count": chapter_output.word_count,
                "suggestions": suggestions
            }
        )
        
        return {
            "status": "success",
            "evaluation_report": report.model_dump(),
            "quality_grade": self._compute_grade(report),
            "ready_for_submission": self._is_ready(report)
        }
    
    def _compute_readability(self, text: str) -> float:
        """
        Compute Flesch Reading Ease score.
        Higher scores = easier to read (0-100 scale typically).
        Academic writing usually scores 30-50.
        """
        try:
            import textstat
            score = textstat.flesch_reading_ease(text)
            return max(0, min(100, score))
        except ImportError:
            # Fallback: simplified calculation
            return self._simple_readability(text)
    
    def _simple_readability(self, text: str) -> float:
        """Simplified Flesch calculation without textstat"""
        sentences = len(re.findall(r'[.!?]+', text)) or 1
        words = len(text.split())
        syllables = sum(self._count_syllables(w) for w in text.split())
        
        if words == 0:
            return 0
        
        asl = words / sentences  # Average Sentence Length
        asw = syllables / words  # Average Syllables per Word
        
        # Flesch formula
        score = 206.835 - (1.015 * asl) - (84.6 * asw)
        return max(0, min(100, score))
    
    def _count_syllables(self, word: str) -> int:
        """Estimate syllable count for a word"""
        word = word.lower()
        count = 0
        vowels = "aeiou"
        prev_vowel = False
        
        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_vowel:
                count += 1
            prev_vowel = is_vowel
        
        # Handle silent e
        if word.endswith('e'):
            count -= 1
        
        return max(1, count)
    
    async def _compute_coherence(self, text: str) -> float:
        """
        Compute coherence score using embedding continuity.
        Measures how smoothly ideas flow between paragraphs.
        """
        # Split into paragraphs
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        if len(paragraphs) < 2:
            return 1.0  # Single paragraph = fully coherent
        
        # Compute similarity between consecutive paragraphs
        similarities = []
        
        for i in range(len(paragraphs) - 1):
            sim = self.similarity_service.semantic_similarity(
                paragraphs[i],
                paragraphs[i + 1]
            )
            similarities.append(sim)
        
        # Average similarity as coherence
        coherence = sum(similarities) / len(similarities) if similarities else 1.0
        
        return coherence
    
    def _compute_verification_stats(
        self,
        results: List[VerificationResult]
    ) -> Dict[str, Any]:
        """Compute verification statistics"""
        if not results:
            return {
                "total": 0,
                "verified": 0,
                "probable": 0,
                "unverified": 0,
                "verified_percent": 100.0
            }
        
        verified = sum(1 for r in results if r.status == VerificationStatus.VERIFIED)
        probable = sum(1 for r in results if r.status == VerificationStatus.PROBABLE)
        unverified = sum(1 for r in results if r.status == VerificationStatus.UNVERIFIED)
        total = len(results)
        
        return {
            "total": total,
            "verified": verified,
            "probable": probable,
            "unverified": unverified,
            "verified_percent": (verified / total * 100) if total > 0 else 100.0
        }
    
    def _generate_suggestions(
        self,
        readability: float,
        coherence: float,
        verification_stats: Dict[str, Any],
        plagiarism_score: float,
        word_count: int
    ) -> List[str]:
        """Generate improvement suggestions based on metrics"""
        suggestions = []
        
        # Readability suggestions
        if readability < 20:
            suggestions.append(
                "Readability is very low. Consider breaking up long sentences "
                "and using simpler vocabulary where possible."
            )
        elif readability < 35:
            suggestions.append(
                "Readability is below typical academic standards. "
                "Review sentence complexity."
            )
        elif readability > 60:
            suggestions.append(
                "Text may be too simple for academic writing. "
                "Consider more precise technical terminology."
            )
        
        # Coherence suggestions
        if coherence < 0.5:
            suggestions.append(
                "Low coherence between paragraphs. Add transitional sentences "
                "to improve logical flow."
            )
        elif coherence < 0.7:
            suggestions.append(
                "Consider strengthening connections between paragraphs "
                "with clearer transitions."
            )
        
        # Verification suggestions
        if verification_stats["unverified"] > 0:
            suggestions.append(
                f"{verification_stats['unverified']} claim(s) could not be verified. "
                "Consider adding more sources or removing unsupported claims."
            )
        
        if verification_stats["verified_percent"] < 80:
            suggestions.append(
                f"Only {verification_stats['verified_percent']:.0f}% of claims are verified. "
                "Add more supporting evidence."
            )
        
        # Plagiarism suggestions
        if plagiarism_score > 0.4:
            suggestions.append(
                f"High lexical overlap ({plagiarism_score:.0%}) with sources. "
                "Further paraphrasing recommended."
            )
        elif plagiarism_score > 0.25:
            suggestions.append(
                "Moderate overlap with sources. Review quoted material."
            )
        
        # Word count
        if word_count < 200:
            suggestions.append(
                "Section is quite short. Consider expanding with more detail."
            )
        
        return suggestions
    
    def _compute_grade(self, report: EvaluationReport) -> str:
        """Compute overall quality grade"""
        score = 0
        
        # Readability (25 points)
        if 30 <= report.readability_score <= 50:
            score += 25
        elif 20 <= report.readability_score <= 60:
            score += 15
        else:
            score += 5
        
        # Coherence (25 points)
        score += report.coherence_score * 25
        
        # Verification (30 points)
        score += (report.verified_claims_percent / 100) * 30
        
        # Plagiarism (20 points) - lower is better
        score += (1 - report.plagiarism_score) * 20
        
        # Convert to grade
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"
    
    def _is_ready(self, report: EvaluationReport) -> bool:
        """Determine if content is ready for submission"""
        return (
            report.verified_claims_percent >= 80 and
            report.plagiarism_score < 0.4 and
            report.unverified_claims == 0 and
            report.coherence_score >= 0.6
        )
