"""
Document upload and management API endpoints
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional, List
import uuid
import os
from pathlib import Path
import tempfile

from ..models.schemas import DocumentUploadResponse, PineconeChunk, BibDBEntry
from ..models.database import DocumentDB, BibliographyDB, init_db
from ..services.chunker import get_chunker
from ..services.pinecone_client import get_pinecone_service


router = APIRouter(prefix="/documents", tags=["documents"])

# Initialize services
init_db()
document_db = DocumentDB()
bib_db = BibliographyDB()
chunker = get_chunker()
pinecone_service = get_pinecone_service()

# Temp upload directory
UPLOAD_DIR = Path(tempfile.gettempdir()) / "thesisforge_uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    bib_id: Optional[str] = Form(None),
    title: Optional[str] = Form(None),
    authors: Optional[str] = Form(None),  # Comma-separated
    year: Optional[int] = Form(None),
    venue: Optional[str] = Form(None),
    doi: Optional[str] = Form(None)
):
    """
    Upload a PDF document for indexing.
    
    The document will be:
    1. Saved temporarily
    2. Chunked into segments
    3. Embedded and stored in Pinecone
    4. Optionally linked to a bibliography entry
    
    If authors and year are not provided, the system will attempt to
    auto-extract them from the filename and document content.
    """
    # Validate file type
    if not file.filename.endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported"
        )
    
    try:
        # Generate document ID
        document_id = f"doc_{uuid.uuid4().hex[:12]}"
        
        # Save file temporarily
        file_path = UPLOAD_DIR / f"{document_id}_{file.filename}"
        content = await file.read()
        
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Process PDF first to get extracted metadata
        chunks, extracted_metadata = chunker.process_pdf(
            pdf_path=str(file_path),
            bib_id=None  # Will set after we determine bib_id
        )
        
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="Could not extract text from PDF"
            )
        
        # Also extract metadata from filename
        filename_metadata = chunker.extract_metadata_from_filename(file.filename)
        
        # Determine final values: user-provided > text-extracted > filename-extracted
        final_authors = None
        if authors:
            final_authors = [a.strip() for a in authors.split(",")]
        elif extracted_metadata.get("authors"):
            final_authors = extracted_metadata["authors"]
        elif filename_metadata.get("authors"):
            final_authors = filename_metadata["authors"]
        
        final_year = year
        if not final_year and extracted_metadata.get("year"):
            final_year = extracted_metadata["year"]
        if not final_year and filename_metadata.get("year"):
            final_year = filename_metadata["year"]
        
        final_title = title
        if not final_title and extracted_metadata.get("title"):
            final_title = extracted_metadata["title"]
        if not final_title and filename_metadata.get("title_hint"):
            final_title = filename_metadata["title_hint"]
        if not final_title:
            final_title = file.filename
        
        final_doi = doi or extracted_metadata.get("doi")
        
        # Create bibliography entry if we have any metadata
        created_bib_id = None
        if bib_id or final_authors or final_year:
            created_bib_id = bib_id or f"ref_{uuid.uuid4().hex[:8]}"
            
            entry = BibDBEntry(
                bib_id=created_bib_id,
                title=final_title,
                authors=final_authors or ["Unknown"],
                year=final_year or 2024,
                venue=venue,
                doi=final_doi,
                verified=bool(final_doi)  # Auto-verify if DOI provided
            )
            
            bib_db.add(entry)
        
        # Update chunks with bib_id
        if created_bib_id:
            for chunk in chunks:
                chunk.bib_id = created_bib_id
        
        # Upload chunks to Pinecone
        result = pinecone_service.upsert_chunks(chunks)
        
        # Register document
        document_db.add(
            document_id=document_id,
            filename=file.filename,
            chunk_count=len(chunks),
            bib_id=created_bib_id
        )
        
        # Cleanup temp file
        try:
            os.remove(file_path)
        except:
            pass
        
        # Build response message with extraction info
        extraction_info = []
        if not authors and final_authors:
            extraction_info.append(f"authors: {', '.join(final_authors)}")
        if not year and final_year:
            extraction_info.append(f"year: {final_year}")
        
        message = f"Successfully indexed {len(chunks)} chunks"
        if extraction_info:
            message += f" (auto-extracted: {'; '.join(extraction_info)})"
        
        return DocumentUploadResponse(
            document_id=document_id,
            filename=file.filename,
            chunk_count=len(chunks),
            bib_id=created_bib_id,
            message=message
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
async def list_documents():
    """List all indexed documents"""
    documents = document_db.list_all()
    
    return {
        "count": len(documents),
        "documents": documents
    }


@router.get("/stats")
async def get_document_stats():
    """Get document and vector statistics"""
    documents = document_db.list_all()
    total_chunks = sum(d.get("chunk_count", 0) for d in documents)
    
    # Get Pinecone stats
    try:
        pinecone_stats = pinecone_service.get_stats()
    except:
        pinecone_stats = {"error": "Could not fetch Pinecone stats"}
    
    return {
        "total_documents": len(documents),
        "total_chunks": total_chunks,
        "pinecone": pinecone_stats
    }


@router.get("/{document_id}")
async def get_document(document_id: str):
    """Get document details"""
    documents = document_db.list_all()
    doc = next((d for d in documents if d["document_id"] == document_id), None)
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get associated bibliography if any
    bib_entry = None
    if doc.get("bib_id"):
        bib_entry = bib_db.get(doc["bib_id"])
        if bib_entry:
            bib_entry = bib_entry.model_dump()
    
    return {
        "document": doc,
        "bibliography": bib_entry
    }


@router.delete("/{document_id}")
async def delete_document(document_id: str):
    """
    Delete a document and its chunks.
    
    WARNING: This is a destructive operation.
    """
    documents = document_db.list_all()
    doc = next((d for d in documents if d["document_id"] == document_id), None)
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    try:
        # Delete chunks from Pinecone
        pinecone_service.delete_by_source(doc["filename"])
        
        # Delete document record
        document_db.delete(document_id)
        
        return {
            "status": "deleted",
            "document_id": document_id,
            "filename": doc["filename"]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

