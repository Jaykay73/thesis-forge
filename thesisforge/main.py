"""
ThesisForge - FastAPI Application Entry Point

Multi-agent RAG-based academic thesis writing system.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from .routers import thesis_router, documents_router, bibliography_router
from .models.database import init_db
from .config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown events"""
    # Startup
    init_db()
    print("ThesisForge initialized - Database ready")
    yield
    # Shutdown
    print("ThesisForge shutting down")


# Create FastAPI app
app = FastAPI(
    title="ThesisForge",
    description="""
## Multi-Agent RAG-Based Academic Thesis Writing System

ThesisForge generates undergraduate thesis chapters (1-5) using:
- **Retrieval-Augmented Generation (RAG)** for grounded content
- **Multi-agent orchestration** for quality control
- **Citation verification** for academic integrity
- **Plagiarism prevention** for originality

### Agents
1. **Planner** - Decomposes requests into tasks
2. **Retriever** - Fetches relevant source chunks
3. **Writer** - Generates academic prose
4. **CitationVerifier** - Validates claims
5. **Paraphraser** - Ensures originality
6. **Evaluator** - Computes quality metrics

### Key Features
- Anti-hallucination: All claims grounded in sources
- DATA GAP reporting when sources insufficient
- Automatic paraphrasing for plagiarism prevention
- Readability and coherence scoring
    """,
    version="0.1.0",
    lifespan=lifespan,
    license_info={
        "name": "MIT",
    }
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(thesis_router)
app.include_router(documents_router)
app.include_router(bibliography_router)


@app.get("/")
async def root():
    """Root endpoint with system info"""
    settings = get_settings()
    
    return {
        "name": "ThesisForge",
        "version": "0.1.0",
        "status": "running",
        "description": "Multi-agent RAG-based academic thesis writing system",
        "config": {
            "embedding_model": settings.embedding_model,
            "llm_model": settings.llm_model,
            "llm_provider": settings.llm_provider,
            "verification_threshold": settings.verification_threshold,
            "plagiarism_warning": settings.plagiarism_warning_threshold,
            "plagiarism_block": settings.plagiarism_block_threshold
        },
        "endpoints": {
            "thesis": "/thesis",
            "documents": "/documents",
            "bibliography": "/bibliography",
            "docs": "/docs"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


# For running with: python -m thesisforge.main
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
