"""
Thesis generation API endpoints
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Optional, List
from pydantic import BaseModel

from ..models.schemas import (
    ThesisRequest, 
    GenerationResponse, 
    ChapterOutput, 
    EvaluationReport,
    DataGap,
    ProvenanceSummary,
    VerificationResult
)
from ..pipelines import ChapterPipeline, AgentOrchestrator
from ..models.database import ArtifactDB
from ..config import THESIS_TEMPLATE


router = APIRouter(prefix="/thesis", tags=["thesis"])

# Pipeline instance
pipeline = ChapterPipeline()
artifact_db = ArtifactDB()


class GenerateRequest(BaseModel):
    """Request body for thesis generation"""
    chapter: int
    topic: str
    word_count: int = 1500
    sections: Optional[List[str]] = None
    style: str = "APA"
    additional_context: Optional[str] = None
    force_approve_plagiarism: bool = False


class VerifyRequest(BaseModel):
    """Request body for text verification"""
    text: str
    source_chunk_ids: Optional[List[str]] = None


@router.post("/generate", response_model=GenerationResponse)
async def generate_chapter(request: GenerateRequest):
    """
    Generate a thesis chapter.
    
    Executes the full pipeline:
    Planner → Retriever → Writer → Verifier → Paraphraser → Evaluator
    
    Returns structured output with text, verification, and evaluation.
    """
    try:
        result = await pipeline.generate(
            chapter=request.chapter,
            topic=request.topic,
            word_count=request.word_count,
            sections=request.sections,
            style=request.style,
            additional_context=request.additional_context,
            force_approve_plagiarism=request.force_approve_plagiarism
        )
        
        # Extract relevant fields for response - create proper Pydantic models
        chapter_output = None
        if result.get("sections"):
            # Combine sections into chapter output
            first_section = result["sections"][0]
            final_text = result.get("final_text", "")
            
            # Create ChapterOutput Pydantic model to avoid serialization issues
            chapter_output = ChapterOutput(
                chapter=request.chapter,
                section=first_section.get("section_name", ""),
                text=final_text,
                sources=[],
                provenance_summaries=[],
                inline_citations=[],
                word_count=len(final_text.split()) if final_text else 0,
                plagiarism_score=first_section.get("plagiarism_score", 0.0),
                verification_results=[]
            )
        
        # Create DataGap Pydantic model if needed
        data_gap = None
        if result.get("data_gaps"):
            gap_data = result["data_gaps"][0]
            if isinstance(gap_data, dict):
                data_gap = DataGap(**gap_data)
            else:
                data_gap = gap_data
        
        # Create EvaluationReport Pydantic model if needed
        evaluation = None
        eval_data = result.get("evaluation")
        if eval_data:
            if isinstance(eval_data, dict):
                evaluation = EvaluationReport(**eval_data)
            else:
                evaluation = eval_data
        
        return GenerationResponse(
            task_id=result.get("session_id", ""),
            status=result.get("status", "unknown"),
            chapter_output=chapter_output,
            data_gap=data_gap,
            evaluation=evaluation,
            artifacts=result.get("artifacts", [])
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/verify")
async def verify_text(request: VerifyRequest):
    """
    Verify existing text against sources.
    
    Checks claims for verification status without full generation.
    """
    try:
        orchestrator = AgentOrchestrator()
        result = await orchestrator.verify_text(
            text=request.text,
            source_chunks=None  # Will retrieve from Pinecone
        )
        
        return {
            "status": "success",
            "verification_results": result.get("verification_results", []),
            "statistics": result.get("statistics", {}),
            "annotated_text": result.get("annotated_text", request.text)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/template")
async def get_thesis_template():
    """Get the thesis template structure"""
    return THESIS_TEMPLATE


@router.get("/template/{chapter}")
async def get_chapter_template(chapter: int):
    """Get template for a specific chapter"""
    chapter_key = f"chapter_{chapter}"
    if chapter_key not in THESIS_TEMPLATE:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter} not found")
    
    return THESIS_TEMPLATE[chapter_key]


@router.get("/artifacts/{task_id}")
async def get_task_artifacts(task_id: str):
    """Get all artifacts for a task/session"""
    artifacts = artifact_db.get_by_task(task_id)
    
    return {
        "task_id": task_id,
        "artifact_count": len(artifacts),
        "artifacts": [
            {
                "type": a.artifact_type.value,
                "agent": a.agent,
                "timestamp": a.timestamp.isoformat(),
                "payload": a.payload
            }
            for a in artifacts
        ]
    }
