"""
Document chunking service for processing PDFs and text documents
"""

from typing import List, Optional, Dict, Any, Tuple
import re
import uuid
from pathlib import Path

from ..config import get_settings
from ..models.schemas import PineconeChunk, BibDBEntry


class DocumentChunker:
    """
    Service for extracting text from documents and chunking them
    for vector storage.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.chunk_size = self.settings.chunk_size  # Target tokens
        self.chunk_overlap = self.settings.chunk_overlap
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[Dict[str, Any]]:
        """
        Extract text from a PDF file with page numbers.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of dicts with 'text' and 'page' keys
        """
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            raise ImportError("PyPDF2 is required. Install with: pip install PyPDF2")
        
        reader = PdfReader(pdf_path)
        pages = []
        
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append({
                    "text": text,
                    "page": i
                })
        
        return pages
    
    def extract_metadata_from_filename(self, filename: str) -> Dict[str, Any]:
        """
        Extract bibliographic metadata from filename patterns.
        
        Common patterns:
        - Smith2020_DeepLearning.pdf
        - Smith_Jones_2020_Title.pdf
        - Smith et al 2020 - Title.pdf
        - 2020_Smith_Title.pdf
        """
        metadata = {}
        
        # Remove extension
        name = re.sub(r'\.[^.]+$', '', filename)
        
        # Pattern 1: Author(s)Year format (e.g., "SmithJones2020" or "Smith2020")
        match = re.match(r'^([A-Z][a-z]+(?:[A-Z][a-z]+)*)(\d{4})', name)
        if match:
            # Split CamelCase into separate author names
            author_str = match.group(1)
            authors = re.findall(r'[A-Z][a-z]+', author_str)
            metadata["authors"] = authors
            metadata["year"] = int(match.group(2))
        
        # Pattern 2: Author_Year or Author-Year format
        if "year" not in metadata:
            match = re.search(r'([A-Z][a-z]+)[-_](\d{4})', name)
            if match:
                metadata["authors"] = [match.group(1)]
                metadata["year"] = int(match.group(2))
        
        # Pattern 3: Year at start (e.g., "2020_Smith")
        if "year" not in metadata:
            match = re.match(r'^(\d{4})[-_]([A-Z][a-z]+)', name)
            if match:
                metadata["year"] = int(match.group(1))
                metadata["authors"] = [match.group(2)]
        
        # Pattern 4: "et al" pattern (e.g., "Smith et al 2020")
        if "authors" not in metadata:
            match = re.search(r'([A-Z][a-z]+)\s*et\s*al\.?\s*(\d{4})?', name)
            if match:
                metadata["authors"] = [match.group(1)]
                if match.group(2):
                    metadata["year"] = int(match.group(2))
        
        # Pattern 5: Multiple authors with underscores (e.g., "Smith_Jones_Brown_2020")
        if "authors" not in metadata:
            parts = re.split(r'[-_]', name)
            authors = []
            for part in parts:
                if re.match(r'^[A-Z][a-z]+$', part):
                    authors.append(part)
                elif re.match(r'^\d{4}$', part) and "year" not in metadata:
                    metadata["year"] = int(part)
            if authors:
                metadata["authors"] = authors
        
        # Try to extract title (whatever comes after year or authors)
        if "year" in metadata:
            # Remove authors and year, use rest as title hint
            title_part = name
            for author in metadata.get("authors", []):
                title_part = re.sub(re.escape(author), '', title_part, flags=re.IGNORECASE)
            title_part = re.sub(str(metadata["year"]), '', title_part)
            title_part = re.sub(r'^[-_\s]+|[-_\s]+$', '', title_part)
            title_part = re.sub(r'[-_]+', ' ', title_part)
            if len(title_part) > 5:
                metadata["title_hint"] = title_part
        
        return metadata
    
    def extract_metadata_from_text(self, text: str) -> Dict[str, Any]:
        """
        Attempt to extract bibliographic metadata from document text.
        Returns extracted fields or empty dict.
        """
        metadata = {}
        
        # Try to find title (usually first non-empty line or largest font)
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        if lines:
            # Assume first substantial line is title
            for line in lines[:5]:
                if len(line) > 10 and len(line) < 200:
                    metadata["title"] = line
                    break
        
        # Try to find year (4 digit number between 1900-2100)
        year_match = re.search(r'\b(19\d{2}|20\d{2})\b', text[:2000])
        if year_match:
            metadata["year"] = int(year_match.group(1))
        
        # Try to find DOI
        doi_match = re.search(r'10\.\d{4,}/[^\s]+', text[:5000])
        if doi_match:
            metadata["doi"] = doi_match.group(0).rstrip('.,;')
        
        # Try to find authors (improved patterns)
        author_patterns = [
            # "by Author Name" or "Author: Name"
            r'(?:by|authors?:?)\s*([A-Z][a-z]+(?:\s+[A-Z]\.?\s*)?[A-Z][a-z]+)',
            # Start of line with name pattern
            r'^([A-Z][a-z]+\s+[A-Z][a-z]+)(?:,|\s+and\s+)',
            # "Name, Name, and Name" pattern
            r'([A-Z][a-z]+(?:\s+[A-Z]\.?)+\s+[A-Z][a-z]+)(?:,\s*(?:and\s+)?)?',
        ]
        
        for pattern in author_patterns:
            matches = re.findall(pattern, text[:3000], re.MULTILINE)
            if matches:
                metadata["authors"] = matches[:5]  # Limit to 5 authors
                break
        
        return metadata
    
    def chunk_text(
        self,
        text: str,
        source_file: str,
        page_start: int = 1,
        bib_id: Optional[str] = None
    ) -> List[PineconeChunk]:
        """
        Chunk text into smaller pieces with overlap.
        Uses sentence-aware splitting.
        
        Args:
            text: Text to chunk
            source_file: Source filename
            page_start: Starting page number
            bib_id: Optional bibliography ID
            
        Returns:
            List of PineconeChunk objects
        """
        # Estimate tokens (rough: 1 token ≈ 4 chars)
        char_limit = self.chunk_size * 4
        overlap_chars = self.chunk_overlap * 4
        
        # Split into sentences
        sentences = self._split_into_sentences(text)
        
        chunks = []
        current_chunk = []
        current_length = 0
        chunk_start_page = page_start
        
        for sentence in sentences:
            sentence_length = len(sentence)
            
            if current_length + sentence_length > char_limit and current_chunk:
                # Create chunk
                chunk_text = ' '.join(current_chunk)
                chunk_id = f"{source_file.replace('.', '_')}_{uuid.uuid4().hex[:8]}"
                
                chunks.append(PineconeChunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    source_file=source_file,
                    page_range=str(chunk_start_page),
                    bib_id=bib_id
                ))
                
                # Keep overlap
                overlap_text = chunk_text[-overlap_chars:] if len(chunk_text) > overlap_chars else ""
                current_chunk = [overlap_text] if overlap_text else []
                current_length = len(overlap_text)
                chunk_start_page = page_start  # Approximate
            
            current_chunk.append(sentence)
            current_length += sentence_length
        
        # Don't forget the last chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            if chunk_text.strip():
                chunk_id = f"{source_file.replace('.', '_')}_{uuid.uuid4().hex[:8]}"
                chunks.append(PineconeChunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    source_file=source_file,
                    page_range=str(chunk_start_page),
                    bib_id=bib_id
                ))
        
        return chunks
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences using basic rules"""
        # Clean up text
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        # Split on sentence boundaries
        # This handles common cases like "Dr.", "Mr.", "e.g.", etc.
        abbreviations = r'(?:Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Jr|Sr|vs|etc|e\.g|i\.e|et al)\.'
        
        # Replace abbreviations temporarily
        text = re.sub(abbreviations, lambda m: m.group(0).replace('.', '<DOT>'), text)
        
        # Split on sentence endings
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        # Restore abbreviations
        sentences = [s.replace('<DOT>', '.') for s in sentences]
        
        return [s.strip() for s in sentences if s.strip()]
    
    def process_pdf(
        self,
        pdf_path: str,
        bib_id: Optional[str] = None
    ) -> Tuple[List[PineconeChunk], Dict[str, Any]]:
        """
        Process a PDF file: extract text, chunk it, and optionally extract metadata.
        
        Args:
            pdf_path: Path to PDF file
            bib_id: Optional bibliography ID to link chunks
            
        Returns:
            Tuple of (chunks, extracted_metadata)
        """
        path = Path(pdf_path)
        filename = path.name
        
        # Extract pages
        pages = self.extract_text_from_pdf(pdf_path)
        
        if not pages:
            return [], {"error": "No text extracted from PDF"}
        
        # Combine all text for metadata extraction
        full_text = '\n\n'.join(p["text"] for p in pages)
        metadata = self.extract_metadata_from_text(full_text)
        
        # Chunk each page
        all_chunks = []
        for page_data in pages:
            page_chunks = self.chunk_text(
                text=page_data["text"],
                source_file=filename,
                page_start=page_data["page"],
                bib_id=bib_id
            )
            all_chunks.extend(page_chunks)
        
        return all_chunks, metadata
    
    def process_text(
        self,
        text: str,
        source_name: str,
        bib_id: Optional[str] = None
    ) -> List[PineconeChunk]:
        """
        Process raw text: chunk it for vector storage.
        
        Args:
            text: Raw text content
            source_name: Name to use as source identifier
            bib_id: Optional bibliography ID
            
        Returns:
            List of chunks
        """
        return self.chunk_text(
            text=text,
            source_file=source_name,
            page_start=1,
            bib_id=bib_id
        )


def get_chunker() -> DocumentChunker:
    """Get document chunker instance"""
    return DocumentChunker()
