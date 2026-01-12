"""
Base Agent class with artifact logging and common functionality
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from ..models.schemas import Artifact, ArtifactType, VerificationResult
from ..models.database import ArtifactDB


class BaseAgent(ABC):
    """
    Base class for all ThesisForge agents.
    Provides common functionality for artifact logging and execution.
    """
    
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.artifact_db = ArtifactDB()
        self.current_task_id: Optional[str] = None
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's main task.
        Must be implemented by subclasses.
        
        Args:
            input_data: Agent-specific input data
            
        Returns:
            Agent-specific output data
        """
        pass
    
    def set_task_id(self, task_id: str) -> None:
        """Set the current task ID for artifact tracking"""
        self.current_task_id = task_id
    
    def generate_task_id(self) -> str:
        """Generate a new unique task ID"""
        return f"task_{uuid.uuid4().hex[:12]}"
    
    def create_artifact(
        self,
        artifact_type: ArtifactType,
        payload: Dict[str, Any],
        retrieved_chunk_ids: Optional[List[str]] = None,
        provenance_summaries: Optional[List[str]] = None,
        verification_results: Optional[List[VerificationResult]] = None,
        plagiarism_scores: Optional[Dict[str, float]] = None,
        generated_text: Optional[str] = None
    ) -> Artifact:
        """
        Create an artifact for this agent's output.
        
        Args:
            artifact_type: Type of artifact
            payload: Agent-specific payload data
            retrieved_chunk_ids: IDs of retrieved chunks used
            provenance_summaries: Summaries of source provenance
            verification_results: Claim verification results
            plagiarism_scores: Plagiarism scores by chunk
            generated_text: Generated text content
            
        Returns:
            Created Artifact object
        """
        if not self.current_task_id:
            self.current_task_id = self.generate_task_id()
        
        artifact = Artifact(
            artifact_type=artifact_type,
            agent=self.agent_name,
            task_id=self.current_task_id,
            timestamp=datetime.utcnow(),
            payload=payload,
            retrieved_chunk_ids=retrieved_chunk_ids or [],
            provenance_summaries=provenance_summaries or [],
            verification_results=verification_results or [],
            plagiarism_scores=plagiarism_scores or {},
            generated_text=generated_text
        )
        
        return artifact
    
    def save_artifact(self, artifact: Artifact) -> str:
        """
        Save an artifact to the database.
        
        Returns:
            Artifact ID
        """
        return self.artifact_db.save(artifact)
    
    def log_and_save(
        self,
        artifact_type: ArtifactType,
        payload: Dict[str, Any],
        **kwargs
    ) -> str:
        """
        Create and save an artifact in one call.
        
        Returns:
            Artifact ID
        """
        artifact = self.create_artifact(artifact_type, payload, **kwargs)
        return self.save_artifact(artifact)
    
    def get_artifacts_for_task(self, task_id: str) -> List[Artifact]:
        """Get all artifacts for a specific task"""
        return self.artifact_db.get_by_task(task_id)
    
    async def validate_input(self, input_data: Dict[str, Any], required_fields: List[str]) -> bool:
        """
        Validate that required fields are present in input.
        
        Raises:
            ValueError if required fields are missing
        """
        missing = [f for f in required_fields if f not in input_data]
        if missing:
            raise ValueError(f"Missing required fields: {missing}")
        return True
