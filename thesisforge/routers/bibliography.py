"""
Bibliography management API endpoints
"""

from fastapi import APIRouter, HTTPException
from typing import Optional, List
from pydantic import BaseModel

from ..models.schemas import BibDBEntry
from ..models.database import BibliographyDB, init_db


router = APIRouter(prefix="/bibliography", tags=["bibliography"])

# Initialize
init_db()
bib_db = BibliographyDB()


class BibEntryCreate(BaseModel):
    """Request body for creating bibliography entry"""
    bib_id: str
    title: str
    authors: List[str]
    year: int
    venue: Optional[str] = None
    doi: Optional[str] = None
    abstract: Optional[str] = None
    verified: bool = False


class BibEntryUpdate(BaseModel):
    """Request body for updating bibliography entry"""
    title: Optional[str] = None
    authors: Optional[List[str]] = None
    year: Optional[int] = None
    venue: Optional[str] = None
    doi: Optional[str] = None
    abstract: Optional[str] = None
    verified: Optional[bool] = None


@router.get("")
async def list_bibliography(
    search: Optional[str] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
    verified_only: bool = False
):
    """
    List all bibliography entries.
    
    Optional filters:
    - search: Search in title and authors
    - year_min/year_max: Filter by publication year
    - verified_only: Only show verified entries
    """
    if search:
        entries = bib_db.search(search)
    else:
        entries = bib_db.list_all()
    
    # Apply filters
    if year_min:
        entries = [e for e in entries if e.year >= year_min]
    if year_max:
        entries = [e for e in entries if e.year <= year_max]
    if verified_only:
        entries = [e for e in entries if e.verified]
    
    return {
        "count": len(entries),
        "entries": [e.model_dump() for e in entries]
    }


@router.post("")
async def create_bibliography_entry(entry: BibEntryCreate):
    """Create a new bibliography entry"""
    bib_entry = BibDBEntry(
        bib_id=entry.bib_id,
        title=entry.title,
        authors=entry.authors,
        year=entry.year,
        venue=entry.venue,
        doi=entry.doi,
        abstract=entry.abstract,
        verified=entry.verified
    )
    
    success = bib_db.add(bib_entry)
    
    if not success:
        raise HTTPException(
            status_code=400,
            detail=f"Entry with bib_id '{entry.bib_id}' already exists"
        )
    
    return {
        "status": "created",
        "entry": bib_entry.model_dump()
    }


@router.get("/{bib_id}")
async def get_bibliography_entry(bib_id: str):
    """Get a specific bibliography entry"""
    entry = bib_db.get(bib_id)
    
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    return entry.model_dump()


@router.put("/{bib_id}")
async def update_bibliography_entry(bib_id: str, update: BibEntryUpdate):
    """Update a bibliography entry"""
    existing = bib_db.get(bib_id)
    
    if not existing:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    # Apply updates
    updated_data = existing.model_dump()
    update_dict = update.model_dump(exclude_unset=True)
    updated_data.update(update_dict)
    
    updated_entry = BibDBEntry(**updated_data)
    success = bib_db.update(updated_entry)
    
    if not success:
        raise HTTPException(status_code=500, detail="Update failed")
    
    return {
        "status": "updated",
        "entry": updated_entry.model_dump()
    }


@router.delete("/{bib_id}")
async def delete_bibliography_entry(bib_id: str):
    """Delete a bibliography entry"""
    existing = bib_db.get(bib_id)
    
    if not existing:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    success = bib_db.delete(bib_id)
    
    if not success:
        raise HTTPException(status_code=500, detail="Delete failed")
    
    return {
        "status": "deleted",
        "bib_id": bib_id
    }


@router.post("/{bib_id}/verify")
async def verify_bibliography_entry(bib_id: str):
    """Mark a bibliography entry as verified"""
    existing = bib_db.get(bib_id)
    
    if not existing:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    existing.verified = True
    bib_db.update(existing)
    
    return {
        "status": "verified",
        "bib_id": bib_id
    }


@router.get("/export/bibtex")
async def export_bibtex():
    """Export all entries as BibTeX format"""
    entries = bib_db.list_all()
    
    bibtex_entries = []
    for entry in entries:
        authors_str = " and ".join(entry.authors)
        bibtex = f"""@article{{{entry.bib_id},
    title = {{{entry.title}}},
    author = {{{authors_str}}},
    year = {{{entry.year}}},"""
        
        if entry.venue:
            bibtex += f"\n    journal = {{{entry.venue}}},"
        if entry.doi:
            bibtex += f"\n    doi = {{{entry.doi}}},"
        
        bibtex = bibtex.rstrip(",") + "\n}"
        bibtex_entries.append(bibtex)
    
    return {
        "format": "bibtex",
        "count": len(bibtex_entries),
        "content": "\n\n".join(bibtex_entries)
    }


@router.get("/export/apa")
async def export_apa():
    """Export all entries in APA format"""
    entries = bib_db.list_all()
    
    apa_entries = []
    for entry in entries:
        # Format authors
        if len(entry.authors) == 1:
            authors_str = entry.authors[0]
        elif len(entry.authors) == 2:
            authors_str = f"{entry.authors[0]} & {entry.authors[1]}"
        else:
            authors_str = ", ".join(entry.authors[:-1]) + f", & {entry.authors[-1]}"
        
        apa = f"{authors_str} ({entry.year}). {entry.title}."
        
        if entry.venue:
            apa += f" {entry.venue}."
        if entry.doi:
            apa += f" https://doi.org/{entry.doi}"
        
        apa_entries.append(apa)
    
    return {
        "format": "apa",
        "count": len(apa_entries),
        "entries": apa_entries
    }
