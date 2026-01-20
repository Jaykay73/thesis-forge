"""
Writer Agent - Generates academic prose grounded in retrieved chunks
"""

from typing import Any, Dict, List, Optional, Tuple
import re

from .base import BaseAgent
from ..models.schemas import (
    ArtifactType, 
    ChapterOutput, 
    ProvenanceSummary,
    RetrievedChunk,
    TaskPlan,
    DataGap
)
from ..config import get_settings
from ..services.llm import get_llm_service
from ..services.citations import get_citation_service
from ..project_context import PROJECT_CONTEXT, get_project_summary, get_chapter_context


class WriterAgent(BaseAgent):
    """
    Writer Agent: Generates academic prose strictly grounded in retrieved chunks.
    
    Responsibilities:
    - Hierarchical summarization of chunks
    - Academic prose generation with formal tone
    - Inline citation insertion (AuthorYear, chunk_id)
    - DATA GAP triggering if insufficient sources
    - Provenance tracking
    
    Follows the NO HALLUCINATION rule strictly.
    """
    
    def __init__(self):
        super().__init__("Writer")
        self.settings = get_settings()
        self.llm_service = get_llm_service()
        self.citation_service = get_citation_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute writing for a section based on retrieved chunks.
        
        Args:
            input_data: Contains:
                - 'task_plan': TaskPlan for the section
                - 'chunks': List of RetrievedChunk dicts
                - 'provenance': Source provenance info
            
        Returns:
            Dict containing ChapterOutput or DataGap
        """
        await self.validate_input(input_data, ["task_plan", "chunks"])
        
        # Parse inputs
        plan_data = input_data["task_plan"]
        if isinstance(plan_data, dict):
            task_plan = TaskPlan(**plan_data)
        else:
            task_plan = plan_data
        
        self.set_task_id(task_plan.task_id)
        
        # Parse chunks
        chunks = []
        for c in input_data["chunks"]:
            if isinstance(c, dict):
                chunks.append(RetrievedChunk(**c))
            else:
                chunks.append(c)
        
        # Check minimum sources
        if len(chunks) < task_plan.required_sources_min:
            return await self._handle_data_gap(task_plan, chunks)
        
        # Step 1: Summarize individual chunks
        chunk_summaries = await self._summarize_chunks(chunks)
        
        # Step 2: Synthesize summaries into coherent overview
        synthesis = await self._synthesize_summaries(
            task_plan.section_name,
            chunk_summaries,
            chunks
        )
        
        # Step 3: Expand into academic prose
        academic_text = await self._expand_to_prose(
            section_name=task_plan.section_name,
            synthesis=synthesis,
            chunks=chunks,
            target_words=task_plan.word_count_target or 500
        )
        
        # Step 4: Resolve citations to proper APA format
        academic_text, references = self.citation_service.resolve_citations_in_text(
            academic_text, chunks
        )
        
        # Build provenance summaries
        provenance_summaries = self._build_provenance(chunks, chunk_summaries)
        
        # Extract citations from text (now in APA format)
        citations = self._extract_apa_citations(academic_text)
        
        # Create output
        output = ChapterOutput(
            chapter=task_plan.chapter,
            section=task_plan.section_name,
            text=academic_text,
            sources=[c.chunk_id for c in chunks],
            provenance_summaries=provenance_summaries,
            inline_citations=citations,
            word_count=len(academic_text.split()),
            plagiarism_score=0.0,  # Will be set by Paraphraser
            verification_results=[]  # Will be set by Verifier
        )
        
        # Log artifact
        self.log_and_save(
            artifact_type=ArtifactType.DRAFT,
            payload={
                "section": task_plan.section_name,
                "word_count": output.word_count,
                "source_count": len(chunks),
                "citations": citations
            },
            retrieved_chunk_ids=[c.chunk_id for c in chunks],
            provenance_summaries=[ps.summary for ps in provenance_summaries],
            generated_text=academic_text
        )
        
        return {
            "status": "success",
            "chapter_output": output.model_dump(),
            "task_id": task_plan.task_id
        }
    
    async def _summarize_chunks(self, chunks: List[RetrievedChunk]) -> List[Dict[str, str]]:
        """Summarize each chunk individually"""
        summaries = []
        
        for chunk in chunks:
            prompt = f"""Summarize the following academic text excerpt in 2-3 sentences.
Focus on the key findings, concepts, or arguments.

Text:
{chunk.text}

Summary:"""
            
            try:
                summary = await self.llm_service.generate(
                    prompt=prompt,
                    system_prompt="You are an academic text summarizer. Be concise and precise.",
                    max_tokens=150,
                    temperature=0.3
                )
                summaries.append({
                    "chunk_id": chunk.chunk_id,
                    "source": chunk.source_file,
                    "summary": summary.strip()
                })
            except Exception:
                # Fallback: use first 200 chars
                summaries.append({
                    "chunk_id": chunk.chunk_id,
                    "source": chunk.source_file,
                    "summary": chunk.text[:200] + "..."
                })
        
        return summaries
    
    async def _synthesize_summaries(
        self,
        section_name: str,
        summaries: List[Dict[str, str]],
        chunks: List[RetrievedChunk]
    ) -> str:
        """Synthesize individual summaries into coherent overview"""
        # Build summary text with source attribution
        summary_text = ""
        for s in summaries:
            summary_text += f"[{s['chunk_id']}] {s['summary']}\n\n"
        
        prompt = f"""Based on these source summaries, create a coherent synthesis for the section "{section_name}".

Source Summaries:
{summary_text}

Instructions:
1. Identify common themes and key points
2. Note any contrasting viewpoints
3. Create a logical flow of ideas
4. Preserve source attribution using [chunk_id] markers

Synthesis:"""
        
        synthesis = await self.llm_service.generate(
            prompt=prompt,
            system_prompt="You are an academic writer synthesizing research sources. Maintain scholarly tone.",
            max_tokens=800,
            temperature=0.4
        )
        
        return synthesis.strip()
    
    async def _expand_to_prose(
        self,
        section_name: str,
        synthesis: str,
        chunks: List[RetrievedChunk],
        target_words: int
    ) -> str:
        """Expand synthesis into full academic prose with traceable citations"""
        # Build source reference mapping for LLM with chunk IDs
        source_lines = []
        chunk_citations = {}  # chunk_id -> APA citation
        unique_citations = set()  # Track unique citation strings
        
        for chunk in chunks:
            if chunk.bib_id:
                bib_entry = self.citation_service.get_bib_entry(chunk.bib_id)
                if bib_entry:
                    apa_cite = self.citation_service.format_apa_inline(bib_entry)
                    chunk_citations[chunk.chunk_id] = apa_cite
                    unique_citations.add(apa_cite)
                    source_lines.append(f"- Source ID: {chunk.chunk_id} -> Use citation: {apa_cite}")
                    continue
            
            # Fallback: extract from filename
            fallback = self.citation_service._extract_citation_from_filename(chunk.source_file)
            chunk_citations[chunk.chunk_id] = fallback
            unique_citations.add(fallback)
            source_lines.append(f"- Source ID: {chunk.chunk_id} -> Use citation: {fallback}")
        
        source_info = "\n".join(source_lines)
        num_unique_sources = len(unique_citations)
        
        # List unique citations prominently
        unique_list = "\n".join([f"  • {cite}" for cite in sorted(unique_citations)])
        
        prompt = f"""Write a formal academic section titled "{section_name}" based STRICTLY on this synthesis.

Synthesis (THIS IS YOUR ONLY SOURCE OF FACTS):
{synthesis}

AVAILABLE SOURCES ({num_unique_sources} unique papers - YOU MUST CITE ALL OF THEM):
{unique_list}

Source-to-Citation Mapping:
{source_info}

=== CRITICAL ANTI-HALLUCINATION RULES ===
1. EVERY factual statement MUST have a citation from the list above
2. If a fact is not in the synthesis, DO NOT include it
3. Do NOT invent statistics, percentages, or numerical data
4. Do NOT claim capabilities or features not mentioned in sources
5. Do NOT use phrases like "studies show" or "research suggests" without a specific citation
6. Unverified claims will be REMOVED from the final text

CITATION REQUIREMENTS:
1. You MUST cite ALL {num_unique_sources} unique sources listed above at least once
2. Distribute citations evenly - do NOT over-cite any single source
3. Each sentence with a factual claim MUST have a citation
4. When making a claim, cite the most relevant source from the list
5. Use exact citation format shown (e.g., (Author, Year) or (Author et al., Year))
6. For multiple sources supporting one claim: (Author1, 2020; Author2, 2021)

DO NOT:
- Use (Source, n.d.), (Source, Year), (Unknown, Year), or made-up citations
- Write ANY factual sentence without a citation from the sources above
- Invent or extrapolate beyond what the synthesis states

Writing Requirements:
1. Write approximately {target_words} words
2. Use formal academic English
3. Use smooth paragraph transitions
4. ONLY write what is supported by the synthesis

Section:"""
        
        # Get project-specific context for enhanced writing
        project_summary = get_project_summary()
        chapter_context = get_chapter_context(section_name)
        
        # Build enhanced system prompt with project context
        system_prompt = f"""You are an expert academic thesis writer for a final year engineering project on an Autonomous Lawn Mower Intelligent System.

PROJECT CONTEXT:
{project_summary}

WRITING GUIDELINES:
- Use precise, technical language appropriate for engineering examiners
- Follow safety-first principles when describing system components
- Account for real-time constraints in system descriptions  
- Apply academic rigor with mathematical explanations where relevant
- Think like an examiner and systems engineer

CRITICAL RULES:
- Do NOT invent fake citations or technical specifications
- Do NOT oversimplify engineering explanations
- Do NOT suggest features outside the defined scope (flat terrain, daylight only, no GPS)
- Use clear headings and structured explanations

You MUST cite ALL {num_unique_sources} sources provided. Distribute citations evenly across all sources. Never invent citations."""
        
        prose = await self.llm_service.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=target_words * 2,
            temperature=0.4
        )
        
        return prose.strip()
    
    def _build_provenance(
        self,
        chunks: List[RetrievedChunk],
        summaries: List[Dict[str, str]]
    ) -> List[ProvenanceSummary]:
        """Build provenance summaries linking text to sources"""
        # Group by source file
        by_source: Dict[str, List[str]] = {}
        summary_by_chunk: Dict[str, str] = {s["chunk_id"]: s["summary"] for s in summaries}
        
        for chunk in chunks:
            source = chunk.source_file
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(chunk.chunk_id)
        
        provenance = []
        for source, chunk_ids in by_source.items():
            # Combine summaries for this source
            source_summaries = [
                summary_by_chunk.get(cid, "")
                for cid in chunk_ids
                if cid in summary_by_chunk
            ]
            combined = " ".join(s for s in source_summaries if s)[:500]
            
            provenance.append(ProvenanceSummary(
                chunk_ids=chunk_ids,
                source_files=[source],
                summary=f"From {source}: {combined}"
            ))
        
        return provenance
    
    def _extract_apa_citations(self, text: str) -> List[str]:
        """Extract APA-style inline citations from generated text"""
        # Pattern for APA: (Author, Year), (Author & Author, Year), (Author et al., Year)
        patterns = [
            r'\([A-Z][a-zA-Z]+,\s*\d{4}\)',           # Single author
            r'\([A-Z][a-zA-Z]+\s*&\s*[A-Z][a-zA-Z]+,\s*\d{4}\)',  # Two authors
            r'\([A-Z][a-zA-Z]+\s+et\s+al\.,\s*\d{4}\)'  # Three+ authors
        ]
        
        citations = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            citations.extend(matches)
        
        return list(set(citations))
    
    async def _handle_data_gap(
        self, 
        task_plan: TaskPlan, 
        chunks: List[RetrievedChunk]
    ) -> Dict[str, Any]:
        """Handle insufficient sources by creating DATA GAP"""
        data_gap = DataGap(
            missing_topics=task_plan.retrieval_keywords[:5],
            recommended_queries=[
                f'"{kw}" academic research' for kw in task_plan.retrieval_keywords[:3]
            ],
            recommended_papers=[
                f"Upload papers related to: {task_plan.section_name}"
            ],
            current_source_count=len(chunks),
            required_source_count=task_plan.required_sources_min
        )
        
        self.log_and_save(
            artifact_type=ArtifactType.DATAGAP,
            payload={
                "section": task_plan.section_name,
                "data_gap": data_gap.model_dump()
            },
            retrieved_chunk_ids=[c.chunk_id for c in chunks]
        )
        
        return {
            "status": "data_gap",
            "data_gap": data_gap.model_dump(),
            "message": f"DATA GAP: Insufficient sources for '{task_plan.section_name}'. Need {task_plan.required_sources_min} sources, found {len(chunks)}."
        }
