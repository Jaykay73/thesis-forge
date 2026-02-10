"""
Multi-Agent Orchestrator - MCP-style coordination of ThesisForge agents
"""

from typing import Any, Dict, List, Optional
from datetime import datetime
import uuid

from ..agents import (
    PlannerAgent,
    RetrieverAgent,
    WriterAgent,
    CitationVerifierAgent,
    ParaphraserAgent,
    EvaluatorAgent
)
from ..models.schemas import (
    ThesisRequest,
    Artifact,
    ArtifactType,
    ChapterOutput,
    EvaluationReport,
    DataGap
)
from ..models.database import ArtifactDB, init_db
from ..services.logger import get_pipeline_logger


class AgentOrchestrator:
    """
    Multi-agent orchestrator for ThesisForge.
    Coordinates the execution pipeline: Planner → Retriever → Writer → Verifier → Paraphraser → Evaluator
    
    Implements MCP-style orchestration with:
    - Sequential agent execution
    - Artifact tracking
    - Error handling and DATA GAP propagation
    - State management across agents
    """
    
    def __init__(self):
        # Initialize database
        init_db()
        
        # Initialize agents
        self.planner = PlannerAgent()
        self.retriever = RetrieverAgent()
        self.writer = WriterAgent()
        self.verifier = CitationVerifierAgent()
        self.paraphraser = ParaphraserAgent()
        self.evaluator = EvaluatorAgent()
        
        # Artifact tracking
        self.artifact_db = ArtifactDB()
        self.session_id: Optional[str] = None
        self.artifacts: List[str] = []
        
        # Pipeline logger
        self.logger = get_pipeline_logger()
    
    def start_session(self) -> str:
        """Start a new orchestration session"""
        self.session_id = f"session_{uuid.uuid4().hex[:12]}"
        self.artifacts = []
        return self.session_id
    
    async def generate_chapter(
        self,
        request: ThesisRequest,
        force_approve_plagiarism: bool = False
    ) -> Dict[str, Any]:
        """
        Execute full chapter generation pipeline.
        
        Pipeline: Planner → Retriever → Writer → Verifier → Paraphraser → Evaluator
        
        Args:
            request: ThesisRequest with chapter, topic, etc.
            force_approve_plagiarism: Bypass plagiarism block if needed
            
        Returns:
            Dict with final output, evaluation, and artifacts
        """
        if not self.session_id:
            self.start_session()
        
        # Start logging
        self.logger.header(f"GENERATING CHAPTER {request.chapter}")
        self.logger.info("Orchestrator", "Starting chapter generation",
            Topic=request.topic,
            Sections=len(request.sections) if request.sections else "auto")
        
        pipeline_result = {
            "session_id": self.session_id,
            "status": "in_progress",
            "chapter": request.chapter,
            "sections": [],
            "data_gaps": [],
            "artifacts": [],
            "evaluation": None,
            "final_text": "",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        try:
            # Step 1: Planning
            self.logger.section("Planner", "Decomposing chapter into sections...")
            plan_result = await self.planner.execute({"request": request.model_dump()})
            
            if plan_result.get("status") != "success":
                self.logger.error("Planner", "Planning failed", error=str(plan_result))
                pipeline_result["status"] = "planning_failed"
                pipeline_result["error"] = plan_result
                return pipeline_result
            
            task_plans = plan_result["task_plans"]
            self.logger.success("Planner", f"Created {len(task_plans)} section tasks")
            for i, tp in enumerate(task_plans, 1):
                keywords = tp.get('retrieval_keywords', [])
                self.logger.info("Planner", f"  {i}. {tp.get('section_name', 'Section')}",
                    keywords=keywords)  # Show all keywords
            
            # Process each section
            total_sections = len(task_plans)
            for idx, task_plan in enumerate(task_plans, 1):
                section_name = task_plan.get('section_name', 'Section')
                self.logger.section("Orchestrator", f"Processing section {idx}/{total_sections}: {section_name}")
                section_result = await self._process_section(
                    task_plan=task_plan,
                    force_approve_plagiarism=force_approve_plagiarism
                )
                
                if section_result.get("status") == "data_gap":
                    pipeline_result["data_gaps"].append(section_result["data_gap"])
                else:
                    pipeline_result["sections"].append(section_result)
            
            # Combine all section texts
            all_texts = []
            for section in pipeline_result["sections"]:
                if "final_text" in section:
                    all_texts.append(f"## {section.get('section_name', 'Section')}\n\n{section['final_text']}")
            
            pipeline_result["final_text"] = "\n\n".join(all_texts)
            total_words = sum(len(s.get('final_text', '').split()) for s in pipeline_result['sections'])
            
            # Overall status
            if pipeline_result["data_gaps"]:
                if pipeline_result["sections"]:
                    pipeline_result["status"] = "partial_success"
                else:
                    pipeline_result["status"] = "data_gap"
            else:
                pipeline_result["status"] = "success"
            
            # Get final evaluation if we have content
            if pipeline_result["sections"]:
                last_section = pipeline_result["sections"][-1]
                if "evaluation" in last_section:
                    pipeline_result["evaluation"] = last_section["evaluation"]
            
            pipeline_result["artifacts"] = self.artifacts
            
            # Final logging
            total_words = sum(len(s.get('final_text', '').split()) for s in pipeline_result['sections'])
            self.logger.complete(
                success=pipeline_result["status"] == "success",
                sections_completed=len(pipeline_result["sections"]),
                total_words=total_words
            )
            
        except Exception as e:
            self.logger.error("Orchestrator", "Pipeline error", error=str(e))
            pipeline_result["status"] = "error"
            pipeline_result["error"] = str(e)
        
        return pipeline_result
    
    async def _process_section(
        self,
        task_plan: Dict[str, Any],
        force_approve_plagiarism: bool = False
    ) -> Dict[str, Any]:
        """Process a single section through the pipeline"""
        section_name = task_plan.get("section_name", "Section")
        section_result = {
            "section_name": section_name,
            "task_id": task_plan.get("task_id"),
            "status": "in_progress"
        }
        
        # Step 2: Retrieval
        self.logger.section("Retriever", f"Fetching sources for: {section_name}")
        retrieval_result = await self.retriever.execute({"task_plan": task_plan})
        
        if retrieval_result.get("status") == "data_gap":
            data_gap = retrieval_result["data_gap"]
            self.logger.data_gap(
                section=section_name,
                found=data_gap.get("current_source_count", 0),
                required=data_gap.get("required_source_count", 5),
                missing_topics=data_gap.get("missing_topics", [])
            )
            section_result["status"] = "data_gap"
            section_result["data_gap"] = data_gap
            return section_result
        
        chunks = retrieval_result.get("chunks", [])
        unique_sources = set(c.get("source_file", "") for c in chunks)
        self.logger.chunks_retrieved(
            raw_count=retrieval_result.get("raw_count", len(chunks)),
            after_rerank=len(chunks),
            unique_sources=len(unique_sources)
        )
        self.logger.sources_list(list(unique_sources))
        
        # Step 3: Writing
        self.logger.section("Writer", f"Generating academic prose for: {section_name}")
        writer_result = await self.writer.execute({
            "task_plan": task_plan,
            "chunks": chunks,
            "provenance": retrieval_result.get("provenance", [])
        })
        
        if writer_result.get("status") == "data_gap":
            section_result["status"] = "data_gap"
            section_result["data_gap"] = writer_result["data_gap"]
            return section_result
        
        chapter_output = writer_result.get("chapter_output", {})
        word_count = chapter_output.get("word_count", 0)
        citations = chapter_output.get("inline_citations", [])
        self.logger.writing_stats(
            word_count=word_count,
            citation_count=len(citations),
            section=section_name
        )
        
        # Step 4: Verification
        self.logger.section("Verifier", "Validating claims against sources...")
        verification_result = await self.verifier.execute({
            "chapter_output": chapter_output,
            "chunks": chunks,
            "task_id": task_plan.get("task_id")
        })
        
        annotated_text = verification_result.get("annotated_text", chapter_output.get("text", ""))
        verification_stats = verification_result.get("statistics", {})
        verified = verification_stats.get("verified", 0)  # Fixed key
        unverified = verification_stats.get("unverified", 0)  # Fixed key
        total_claims = verification_stats.get("total_claims", verified + unverified)
        self.logger.verification_stats(verified, unverified, total_claims)
        
        # Step 5: Plagiarism Check & Paraphrasing
        self.logger.section("Paraphraser", "Checking for plagiarism...")
        chapter_output_for_plag = dict(chapter_output)
        chapter_output_for_plag["text"] = annotated_text
        
        paraphrase_result = await self.paraphraser.execute({
            "chapter_output": chapter_output_for_plag,
            "chunks": chunks,
            "task_id": task_plan.get("task_id"),
            "force_approve": force_approve_plagiarism
        })
        
        plagiarism_score = paraphrase_result.get("plagiarism_score", 0.0)
        rewritten = paraphrase_result.get("paraphrased", False)
        self.logger.plagiarism_stats(plagiarism_score, rewritten)
        
        if paraphrase_result.get("status") == "blocked":
            self.logger.error("Paraphraser", "BLOCKED - Plagiarism too high",
                overlap=f"{plagiarism_score:.1%}")
            section_result["status"] = "blocked_plagiarism"
            section_result["plagiarism_info"] = {
                "max_overlap": paraphrase_result.get("max_overlap"),
                "matching_phrases": paraphrase_result.get("matching_phrases", [])[:5]
            }
            section_result["requires_approval"] = True
            return section_result
        
        final_text = paraphrase_result.get("result_text", annotated_text)
        
        # Step 6: Evaluation
        self.logger.section("Evaluator", "Computing quality metrics...")
        eval_chapter = dict(chapter_output)
        eval_chapter["text"] = final_text
        
        eval_result = await self.evaluator.execute({
            "chapter_output": eval_chapter,
            "verification_results": verification_result.get("verification_results", []),
            "plagiarism_score": plagiarism_score,
            "task_id": task_plan.get("task_id")
        })
        
        eval_report = eval_result.get("evaluation_report", {})
        quality_grade = eval_result.get("quality_grade", "N/A")
        self.logger.quality_score(quality_grade, {
            "Readability": eval_report.get("readability_score", 0),
            "Coherence": eval_report.get("coherence_score", 0),
            "Citation Density": eval_report.get("citation_density", 0),
            "Verification": eval_report.get("verification_rate", 0),
        })
        
        # Compile section result
        section_result["status"] = "success"
        section_result["final_text"] = final_text
        section_result["word_count"] = len(final_text.split())
        section_result["verification"] = verification_stats
        section_result["plagiarism_score"] = plagiarism_score
        section_result["evaluation"] = eval_result.get("evaluation_report", {})
        section_result["quality_grade"] = eval_result.get("quality_grade", "N/A")
        section_result["ready_for_submission"] = eval_result.get("ready_for_submission", False)
        
        return section_result
    
    async def verify_text(
        self,
        text: str,
        source_chunks: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Verify existing text against sources.
        Standalone verification without full generation.
        """
        # Create minimal chapter output
        chapter_output = {
            "chapter": 0,
            "section": "verification",
            "text": text,
            "sources": [],
            "provenance_summaries": [],
            "inline_citations": [],
            "word_count": len(text.split()),
            "plagiarism_score": 0.0,
            "verification_results": []
        }
        
        result = await self.verifier.execute({
            "chapter_output": chapter_output,
            "chunks": source_chunks or []
        })
        
        return result
    
    def get_session_artifacts(self) -> List[Artifact]:
        """Get all artifacts for current session"""
        if not self.session_id:
            return []
        
        return self.artifact_db.get_by_task(self.session_id)
