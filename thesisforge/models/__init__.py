"""
Models package initialization
"""

from .schemas import (
    PineconeChunk,
    BibDBEntry,
    Artifact,
    ThesisRequest,
    VerificationResult,
    TaskPlan,
    ChapterOutput,
    DataGap,
    EvaluationReport
)

from .database import (
    get_db,
    init_db,
    BibliographyDB,
    ArtifactDB
)

__all__ = [
    "PineconeChunk",
    "BibDBEntry", 
    "Artifact",
    "ThesisRequest",
    "VerificationResult",
    "TaskPlan",
    "ChapterOutput",
    "DataGap",
    "EvaluationReport",
    "get_db",
    "init_db",
    "BibliographyDB",
    "ArtifactDB"
]
