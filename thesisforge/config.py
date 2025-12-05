"""
Configuration management for ThesisForge
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Pinecone Configuration
    pinecone_api_key: str = Field(default="", description="Pinecone API key")
    pinecone_index_name: str = Field(default="thesisforge", description="Pinecone index name")
    pinecone_host: Optional[str] = Field(default=None, description="Pinecone host URL")
    
    # LLM Configuration
    openrouter_api_key: Optional[str] = Field(default=None, description="OpenRouter API key")
    groq_api_key: Optional[str] = Field(default=None, description="Groq API key")
    llm_provider: str = Field(default="openrouter", description="LLM provider: openrouter or groq")
    llm_model: str = Field(default="meta-llama/llama-3.1-70b-instruct", description="LLM model name")
    
    # Embedding Configuration
    embedding_model: str = Field(default="all-MiniLM-L6-v2", description="Sentence transformer model")
    
    # Database
    database_url: str = Field(default="sqlite:///./thesisforge.db", description="Database URL")
    
    # RAG Parameters
    retrieval_top_k: int = Field(default=60, description="Initial retrieval count")
    rerank_top_k: int = Field(default=30, description="Post-reranking count")
    max_chunks_per_source: int = Field(default=2, description="Max chunks from single source for diversity")
    verification_threshold: float = Field(default=0.75, description="Claim verification threshold")
    plagiarism_warning_threshold: float = Field(default=0.4, description="Plagiarism warning threshold")
    plagiarism_block_threshold: float = Field(default=0.6, description="Plagiarism block threshold")
    chunk_size: int = Field(default=600, description="Target chunk size in tokens")
    chunk_overlap: int = Field(default=100, description="Chunk overlap in tokens")
    min_sources_per_claim: int = Field(default=3, description="Minimum sources per major claim")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Thesis template structure
THESIS_TEMPLATE = {
    "chapter_1": {
        "title": "Introduction",
        "sections": [
            "Background",
            "Problem Statement", 
            "Objectives",
            "Research Questions",
            "Scope and Limitations"
        ]
    },
    "chapter_2": {
        "title": "Literature Review",
        "sections": [
            "Conceptual Review",
            "Theoretical Review",
            "Empirical Review",
            "Summary of Literature"
        ]
    },
    "chapter_3": {
        "title": "Methodology",
        "sections": [
            "System Architecture",
            "Methodology",
            "Algorithms",
            "Dataset Description",
            "Evaluation Metrics"
        ]
    },
    "chapter_4": {
        "title": "Results and Discussion",
        "sections": [
            "Results",
            "Discussion"
        ]
    },
    "chapter_5": {
        "title": "Conclusion and Recommendations",
        "sections": [
            "Conclusion",
            "Recommendations",
            "Future Work"
        ]
    }
}
