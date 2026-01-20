"""
Retriever Agent - Retrieves and re-ranks relevant chunks from Pinecone
"""

from typing import Any, Dict, List, Optional

from .base import BaseAgent
from ..models.schemas import ArtifactType, RetrievedChunk, TaskPlan, DataGap
from ..config import get_settings
from ..services.pinecone_client import get_pinecone_service
from ..services.similarity import get_similarity_service


class RetrieverAgent(BaseAgent):
    """
    Retriever Agent: Fetches relevant document chunks from Pinecone.
    
    Responsibilities:
    - Embed query keywords
    - Query Pinecone (top_k=40)
    - Re-rank results using cross-encoder or semantic similarity
    - Filter by minimum similarity threshold
    - Report DATA GAP if insufficient sources
    
    Returns chunks with provenance information.
    """
    
    def __init__(self):
        super().__init__("Retriever")
        self.settings = get_settings()
        self.pinecone_service = get_pinecone_service()
        self.similarity_service = get_similarity_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute retrieval for a task plan.
        
        Args:
            input_data: Contains 'task_plan' (TaskPlan or dict) and optionally 'query_override'
            
        Returns:
            Dict containing retrieved chunks or data gap
        """
        await self.validate_input(input_data, ["task_plan"])
        
        # Parse task plan
        plan_data = input_data["task_plan"]
        if isinstance(plan_data, dict):
            task_plan = TaskPlan(**plan_data)
        else:
            task_plan = plan_data
        
        self.set_task_id(task_plan.task_id)
        
        # Build query from keywords
        query = input_data.get("query_override") or self._build_query(task_plan)
        
        # Retrieve from Pinecone
        # Using lower min_score to allow more documents through initial filter
        # The reranking step will sort by relevance
        raw_results = self.pinecone_service.query(
            query_text=query,
            top_k=self.settings.retrieval_top_k,
            min_score=0.3  # Lowered from 0.5 to capture more relevant docs
        )
        
        # Re-rank results
        reranked = await self._rerank(query, raw_results)
        
        # Apply source diversity - limit chunks per source to ensure all papers represented
        diverse_chunks = self._apply_source_diversity(reranked)
        
        # Take top k after diversity filtering
        top_chunks = diverse_chunks[:self.settings.rerank_top_k]
        
        # Check for data gap
        if len(top_chunks) < task_plan.required_sources_min:
            data_gap = self._create_data_gap(
                task_plan=task_plan,
                found_count=len(top_chunks),
                required_count=task_plan.required_sources_min
            )
            
            # Log artifact
            self.log_and_save(
                artifact_type=ArtifactType.DATAGAP,
                payload={
                    "data_gap": data_gap.model_dump(),
                    "query": query,
                    "found_chunks": len(top_chunks)
                },
                retrieved_chunk_ids=[c.chunk_id for c in top_chunks]
            )
            
            return {
                "status": "data_gap",
                "data_gap": data_gap.model_dump(),
                "partial_chunks": [c.model_dump() for c in top_chunks]
            }
        
        # Prepare provenance summaries
        provenance = self._build_provenance(top_chunks)
        
        # Log retrieval artifact
        self.log_and_save(
            artifact_type=ArtifactType.RETRIEVAL,
            payload={
                "query": query,
                "total_retrieved": len(raw_results),
                "after_rerank": len(top_chunks),
                "chunks": [c.model_dump() for c in top_chunks]
            },
            retrieved_chunk_ids=[c.chunk_id for c in top_chunks],
            provenance_summaries=provenance
        )
        
        return {
            "status": "success",
            "chunks": [c.model_dump() for c in top_chunks],
            "chunk_count": len(top_chunks),
            "raw_count": len(raw_results),  # Before reranking
            "provenance": provenance,
            "task_id": task_plan.task_id
        }
    
    def _build_query(self, task_plan: TaskPlan) -> str:
        """Build search query from task plan keywords"""
        # Combine keywords with section name
        query_parts = [task_plan.section_name] + task_plan.retrieval_keywords
        return " ".join(query_parts)
    
    async def _rerank(
        self, 
        query: str, 
        chunks: List[RetrievedChunk]
    ) -> List[RetrievedChunk]:
        """
        Re-rank chunks using semantic similarity.
        In production, this could use a cross-encoder model.
        """
        if not chunks:
            return []
        
        # Use semantic similarity for re-ranking
        chunk_texts = [c.text for c in chunks]
        results = self.similarity_service.batch_verify_claims(
            claims=[query],
            source_chunks=chunk_texts,
            threshold=0.0
        )
        
        # Get individual similarities
        chunk_scores = []
        for i, chunk in enumerate(chunks):
            sim = self.similarity_service.semantic_similarity(query, chunk.text)
            chunk_scores.append((sim, chunk))
        
        # Sort by similarity
        chunk_scores.sort(key=lambda x: x[0], reverse=True)
        
        # Update scores in chunks
        reranked = []
        for score, chunk in chunk_scores:
            # Create new chunk with updated score
            reranked.append(RetrievedChunk(
                chunk_id=chunk.chunk_id,
                text=chunk.text,
                source_file=chunk.source_file,
                page_range=chunk.page_range,
                bib_id=chunk.bib_id,
                cosine_score=score,  # Use reranked score
                snippet=chunk.snippet
            ))
        
        return reranked
    
    def _apply_source_diversity(
        self, 
        chunks: List[RetrievedChunk]
    ) -> List[RetrievedChunk]:
        """
        Apply source diversity to ensure all papers are represented.
        
        Algorithm:
        1. Group chunks by source file
        2. Take up to max_chunks_per_source from each source (round-robin)
        3. This ensures all unique papers contribute before any paper dominates
        """
        if not chunks:
            return []
        
        max_per_source = self.settings.max_chunks_per_source
        
        # Group chunks by source file, maintaining score order within groups
        by_source: Dict[str, List[RetrievedChunk]] = {}
        for chunk in chunks:
            source = chunk.source_file
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(chunk)
        
        # Round-robin selection: take 1 from each source, then 2nd from each, etc.
        diverse_chunks = []
        sources = list(by_source.keys())
        
        for round_num in range(max_per_source):
            for source in sources:
                source_chunks = by_source[source]
                if round_num < len(source_chunks):
                    diverse_chunks.append(source_chunks[round_num])
        
        return diverse_chunks
    
    def _build_provenance(self, chunks: List[RetrievedChunk]) -> List[str]:
        """Build provenance summaries for chunks"""
        summaries = []
        
        # Group by source file
        by_source: Dict[str, List[RetrievedChunk]] = {}
        for chunk in chunks:
            source = chunk.source_file
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(chunk)
        
        for source, source_chunks in by_source.items():
            pages = set()
            for c in source_chunks:
                if c.page_range:
                    pages.add(c.page_range)
            
            page_str = ", ".join(sorted(pages)) if pages else "N/A"
            bib_id = source_chunks[0].bib_id or "UNVERIFIED_REFERENCE"
            
            summaries.append(
                f"Source: {source} (pages: {page_str}, ref: {bib_id}, chunks: {len(source_chunks)})"
            )
        
        return summaries
    
    def _create_data_gap(
        self, 
        task_plan: TaskPlan, 
        found_count: int,
        required_count: int
    ) -> DataGap:
        """Create a DATA GAP artifact when insufficient sources found"""
        # Generate recommended queries
        recommended_queries = []
        for keyword in task_plan.retrieval_keywords[:3]:
            recommended_queries.append(f'"{keyword}" academic research')
            recommended_queries.append(f'{keyword} systematic review')
        
        recommended_queries.append(f'{task_plan.section_name} {task_plan.retrieval_keywords[0] if task_plan.retrieval_keywords else ""}')
        
        return DataGap(
            missing_topics=task_plan.retrieval_keywords[:5],
            recommended_queries=recommended_queries[:6],
            recommended_papers=[
                f"Search for papers on: {' '.join(task_plan.retrieval_keywords[:3])}"
            ],
            current_source_count=found_count,
            required_source_count=required_count
        )
    
    async def retrieve_for_claim(
        self, 
        claim: str, 
        top_k: int = 5
    ) -> List[RetrievedChunk]:
        """
        Retrieve chunks specifically for verifying a claim.
        Used by CitationVerifier.
        """
        results = self.pinecone_service.query(
            query_text=claim,
            top_k=top_k,
            min_score=0.5
        )
        return results
