"""
Chapter Generation Pipeline - High-level interface for thesis generation
"""

from typing import Any, Dict, List, Optional

from .orchestrator import AgentOrchestrator
from ..models.schemas import ThesisRequest
from ..config import THESIS_TEMPLATE


class ChapterPipeline:
    """
    High-level pipeline for chapter generation.
    Provides simplified interface to the orchestrator.
    """
    
    def __init__(self):
        self.orchestrator = AgentOrchestrator()
    
    async def generate(
        self,
        chapter: int,
        topic: str,
        word_count: int = 1500,
        sections: Optional[List[str]] = None,
        style: str = "APA",
        additional_context: Optional[str] = None,
        force_approve_plagiarism: bool = False
    ) -> Dict[str, Any]:
        """
        Generate a thesis chapter.
        
        Args:
            chapter: Chapter number (1-5)
            topic: Research topic
            word_count: Target word count
            sections: Specific sections (optional, defaults to all)
            style: Citation style (default APA)
            additional_context: Extra context for generation
            force_approve_plagiarism: Bypass plagiarism blocking
            
        Returns:
            Generation result with text, evaluation, and artifacts
        """
        request = ThesisRequest(
            chapter=chapter,
            topic=topic,
            word_count=word_count,
            sections=sections,
            style=style,
            additional_context=additional_context
        )
        
        # Start session
        session_id = self.orchestrator.start_session()
        
        # Generate
        result = await self.orchestrator.generate_chapter(
            request=request,
            force_approve_plagiarism=force_approve_plagiarism
        )
        
        return result
    
    async def generate_section(
        self,
        chapter: int,
        section: str,
        topic: str,
        word_count: int = 500
    ) -> Dict[str, Any]:
        """Generate a single section"""
        return await self.generate(
            chapter=chapter,
            topic=topic,
            word_count=word_count,
            sections=[section]
        )
    
    def get_chapter_structure(self, chapter: int) -> Dict[str, Any]:
        """Get the template structure for a chapter"""
        chapter_key = f"chapter_{chapter}"
        if chapter_key not in THESIS_TEMPLATE:
            return {"error": f"Invalid chapter number: {chapter}"}
        
        return THESIS_TEMPLATE[chapter_key]
    
    def get_all_chapters(self) -> Dict[str, Any]:
        """Get structure for all chapters"""
        return THESIS_TEMPLATE


# Convenience function for CLI/testing
async def run_chapter_generation(
    chapter: int,
    topic: str,
    word_count: int = 1500,
    sections: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Run chapter generation (convenience function).
    
    Example:
        result = await run_chapter_generation(
            chapter=2,
            topic="Retrieval-Augmented Generation in academic writing",
            word_count=1500
        )
    """
    pipeline = ChapterPipeline()
    return await pipeline.generate(
        chapter=chapter,
        topic=topic,
        word_count=word_count,
        sections=sections
    )
