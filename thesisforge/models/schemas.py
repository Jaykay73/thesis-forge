"""
Pydantic schemas for ThesisForge data structures
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class VerificationStatus(str, Enum):
    """Verification status for claims"""
    VERIFIED = "verified"           # similarity >= 0.75
    PROBABLE = "probable"           # 0.5 <= similarity < 0.75
    UNVERIFIED = "unverified"       # similarity < 0.5


class ArtifactType(str, Enum):
    """Types of artifacts produced by agents"""
    PLAN = "plan"
    RETRIEVAL = "retrieval"
    DRAFT = "draft"
    VERIFICATION = "verification"
    EVALUATION = "evaluation"
    DATAGAP = "datagap"


# ============== Core Data Structures ==============

class PineconeChunk(BaseModel):
    """Represents a chunk stored in Pinecone"""
    chunk_id: str = Field(..., description="Unique identifier for the chunk")
    text: str = Field(..., description="Chunk text content")
    source_file: str = Field(..., description="Source document filename")
    page_range: Optional[str] = Field(None, description="Page range in source, e.g. '1-3'")
    bib_id: Optional[str] = Field(None, description="Associated bibliography entry ID")
    embedding: Optional[List[float]] = Field(None, description="Vector embedding")
    
    class Config:
        json_schema_extra = {
            "example": {
                "chunk_id": "doc123_chunk_5",
                "text": "Retrieval-augmented generation combines...",
                "source_file": "jones2023_rag_review.pdf",
                "page_range": "12-13",
                "bib_id": "jones2023"
            }
        }


class BibDBEntry(BaseModel):
    """Bibliography database entry"""
    bib_id: str = Field(..., description="Unique bibliography identifier")
    title: str = Field(..., description="Publication title")
    authors: List[str] = Field(..., description="List of authors")
    year: int = Field(..., description="Publication year")
    venue: Optional[str] = Field(None, description="Journal/Conference name")
    doi: Optional[str] = Field(None, description="Digital Object Identifier")
    verified: bool = Field(default=False, description="Whether entry has been verified")
    abstract: Optional[str] = Field(None, description="Paper abstract")
    
    class Config:
        json_schema_extra = {
            "example": {
                "bib_id": "lewis2020rag",
                "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
                "authors": ["Patrick Lewis", "Ethan Perez", "Aleksandra Piktus"],
                "year": 2020,
                "venue": "NeurIPS",
                "doi": "10.48550/arXiv.2005.11401",
                "verified": True
            }
        }


class RetrievedChunk(BaseModel):
    """A chunk retrieved from Pinecone with similarity score"""
    chunk_id: str
    text: str
    source_file: str
    page_range: Optional[str] = None
    bib_id: Optional[str] = None
    cosine_score: float = Field(..., ge=0, le=1)
    snippet: Optional[str] = Field(None, description="Highlighted snippet")


class VerificationResult(BaseModel):
    """Result of verifying a claim against sources"""
    claim: str = Field(..., description="The factual claim being verified")
    chunk_id: Optional[str] = Field(None, description="Supporting chunk ID")
    similarity: float = Field(..., ge=0, le=1, description="Cosine similarity score")
    status: VerificationStatus = Field(..., description="Verification status")
    source_snippet: Optional[str] = Field(None, description="Relevant source text")


class ProvenanceSummary(BaseModel):
    """Summary of source provenance for a section"""
    chunk_ids: List[str] = Field(default_factory=list)
    source_files: List[str] = Field(default_factory=list)
    summary: str = Field(..., description="Synthesized summary of sources")


# ============== Agent Input/Output Schemas ==============

class TaskPlan(BaseModel):
    """Output from Planner agent"""
    task_id: str = Field(..., description="Unique task identifier")
    section_name: str = Field(..., description="Thesis section to generate")
    chapter: int = Field(..., ge=1, le=5, description="Chapter number")
    retrieval_keywords: List[str] = Field(..., description="Keywords for retrieval")
    required_sources_min: int = Field(default=3, description="Minimum required sources")
    verification_rules: Dict[str, Any] = Field(default_factory=dict)
    word_count_target: Optional[int] = Field(None, description="Target word count")


class ThesisRequest(BaseModel):
    """User request to generate thesis content"""
    chapter: int = Field(..., ge=1, le=5, description="Chapter number (1-5)")
    sections: Optional[List[str]] = Field(None, description="Specific sections, or all if None")
    word_count: int = Field(default=1500, description="Target word count")
    style: str = Field(default="APA", description="Citation style")
    topic: str = Field(..., description="Research topic/focus")
    additional_context: Optional[str] = Field(None, description="Extra context for generation")


class ChapterOutput(BaseModel):
    """Output from Writer agent for a chapter section"""
    chapter: int
    section: str
    text: str = Field(..., description="Generated academic prose")
    sources: List[str] = Field(default_factory=list, description="Cited chunk IDs")
    provenance_summaries: List[ProvenanceSummary] = Field(default_factory=list)
    inline_citations: List[str] = Field(default_factory=list, description="(Author, Year) citations")
    word_count: int = Field(default=0)
    plagiarism_score: float = Field(default=0.0, ge=0, le=1)
    verification_results: List[VerificationResult] = Field(default_factory=list)


class DataGap(BaseModel):
    """Reported when insufficient sources exist"""
    missing_topics: List[str] = Field(..., description="Topics without sufficient sources")
    recommended_queries: List[str] = Field(..., description="Suggested search queries")
    recommended_papers: List[str] = Field(default_factory=list, description="Papers to upload")
    current_source_count: int = Field(default=0)
    required_source_count: int = Field(default=3)


class EvaluationReport(BaseModel):
    """Output from Evaluator agent"""
    readability_score: float = Field(..., description="Flesch readability score")
    coherence_score: float = Field(..., ge=0, le=1, description="Embedding continuity score")
    verified_claims_percent: float = Field(..., ge=0, le=100)
    plagiarism_score: float = Field(..., ge=0, le=1)
    total_claims: int = Field(default=0)
    verified_claims: int = Field(default=0)
    unverified_claims: int = Field(default=0)
    improvement_suggestions: List[str] = Field(default_factory=list)


# ============== Artifact Schema ==============

class Artifact(BaseModel):
    """Universal artifact format for agent outputs"""
    artifact_type: ArtifactType
    agent: str = Field(..., description="Agent that produced this artifact")
    task_id: str = Field(..., description="Associated task ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    payload: Dict[str, Any] = Field(..., description="Agent-specific output data")
    retrieved_chunk_ids: List[str] = Field(default_factory=list)
    provenance_summaries: List[str] = Field(default_factory=list)
    verification_results: List[VerificationResult] = Field(default_factory=list)
    plagiarism_scores: Dict[str, float] = Field(default_factory=dict)
    generated_text: Optional[str] = Field(None)
    
    class Config:
        json_schema_extra = {
            "example": {
                "artifact_type": "draft",
                "agent": "Writer",
                "task_id": "task_ch2_lit_review_001",
                "timestamp": "2024-01-15T10:30:00Z",
                "payload": {"section": "Conceptual Review", "word_count": 500},
                "retrieved_chunk_ids": ["chunk_001", "chunk_002"],
                "provenance_summaries": ["Based on Lewis et al. (2020)..."],
                "verification_results": [],
                "plagiarism_scores": {"chunk_001": 0.15, "chunk_002": 0.22}
            }
        }


# ============== API Request/Response Schemas ==============

class DocumentUploadResponse(BaseModel):
    """Response after uploading a document"""
    document_id: str
    filename: str
    chunk_count: int
    bib_id: Optional[str] = None
    message: str


class GenerationResponse(BaseModel):
    """Response from thesis generation endpoint"""
    task_id: str
    status: str
    chapter_output: Optional[ChapterOutput] = None
    data_gap: Optional[DataGap] = None
    evaluation: Optional[EvaluationReport] = None
    artifacts: List[str] = Field(default_factory=list, description="Artifact IDs generated")
