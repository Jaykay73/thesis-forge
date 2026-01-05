"""
Citation Service - Formats citations in APA style using bibliography database
"""

import re
from typing import Dict, List, Optional, Tuple
from ..models.database import BibliographyDB
from ..models.schemas import BibDBEntry, RetrievedChunk


class CitationService:
    """
    Service for formatting citations in APA style.
    
    Responsibilities:
    - Look up bibliography entries by bib_id
    - Format in-text citations in APA style
    - Generate reference list entries
    - Resolve UNVERIFIED_REFERENCE placeholders
    """
    
    def __init__(self):
        self.bib_db = BibliographyDB()
        self._cache: Dict[str, BibDBEntry] = {}
    
    def get_bib_entry(self, bib_id: str) -> Optional[BibDBEntry]:
        """Get bibliography entry by ID with caching"""
        if bib_id in self._cache:
            return self._cache[bib_id]
        
        entry = self.bib_db.get(bib_id)
        if entry:
            self._cache[bib_id] = entry
        return entry
    
    def format_apa_inline(self, bib_entry: BibDBEntry) -> str:
        """
        Format an in-text citation in APA style.
        
        Examples:
        - 1 author: (Smith, 2020)
        - 2 authors: (Smith & Jones, 2020)
        - 3+ authors: (Smith et al., 2020)
        """
        authors = bib_entry.authors
        year = bib_entry.year
        
        if len(authors) == 0:
            return f"(Unknown, {year})"
        elif len(authors) == 1:
            last_name = self._extract_last_name(authors[0])
            return f"({last_name}, {year})"
        elif len(authors) == 2:
            last1 = self._extract_last_name(authors[0])
            last2 = self._extract_last_name(authors[1])
            return f"({last1} & {last2}, {year})"
        else:
            last_name = self._extract_last_name(authors[0])
            return f"({last_name} et al., {year})"
    
    def format_apa_reference(self, bib_entry: BibDBEntry) -> str:
        """
        Format a full reference list entry in APA style.
        
        Example:
        Smith, J. A., & Jones, B. C. (2020). Title of the article. 
            Journal Name, 15(2), 123-145. https://doi.org/10.xxxx/xxxxx
        """
        # Format authors
        formatted_authors = []
        for author in bib_entry.authors:
            formatted_authors.append(self._format_author_apa(author))
        
        if len(formatted_authors) == 1:
            author_str = formatted_authors[0]
        elif len(formatted_authors) == 2:
            author_str = f"{formatted_authors[0]}, & {formatted_authors[1]}"
        elif len(formatted_authors) <= 20:
            author_str = ", ".join(formatted_authors[:-1]) + f", & {formatted_authors[-1]}"
        else:
            # APA 7th: List first 19 authors, ellipsis, then last author
            author_str = ", ".join(formatted_authors[:19]) + ", ... " + formatted_authors[-1]
        
        # Build reference
        reference = f"{author_str} ({bib_entry.year}). {bib_entry.title}"
        
        # Add period if title doesn't end with punctuation
        if not reference.endswith(('.', '?', '!')):
            reference += "."
        
        # Add venue/journal
        if bib_entry.venue:
            reference += f" *{bib_entry.venue}*."
        
        # Add DOI
        if bib_entry.doi:
            reference += f" https://doi.org/{bib_entry.doi}"
        
        return reference
    
    def _extract_last_name(self, full_name: str) -> str:
        """Extract last name from full name"""
        parts = full_name.strip().split()
        if not parts:
            return "Unknown"
        return parts[-1]
    
    def _format_author_apa(self, full_name: str) -> str:
        """
        Format author name for APA reference list.
        "John A. Smith" -> "Smith, J. A."
        """
        parts = full_name.strip().split()
        if not parts:
            return "Unknown"
        
        if len(parts) == 1:
            return parts[0]
        
        last_name = parts[-1]
        initials = [f"{p[0]}." for p in parts[:-1] if p]
        
        return f"{last_name}, {' '.join(initials)}"
    
    def resolve_citations_in_text(
        self,
        text: str,
        chunks: List[RetrievedChunk]
    ) -> Tuple[str, List[str]]:
        """
        Resolve placeholder citations in text to proper APA format.
        
        Args:
            text: Generated text with (bib_ref, chunk_id) citations
            chunks: Retrieved chunks used for generation
            
        Returns:
            Tuple of (resolved_text, list of APA references)
        """
        # Build chunk_id to bib_id mapping AND chunk_id to source_file mapping
        chunk_to_bib: Dict[str, str] = {}
        chunk_to_source: Dict[str, str] = {}
        for chunk in chunks:
            chunk_to_source[chunk.chunk_id] = chunk.source_file
            if chunk.bib_id:
                chunk_to_bib[chunk.chunk_id] = chunk.bib_id
        
        # Find all citation patterns: (something, chunk_id) or (UNVERIFIED_REFERENCE, id)
        citation_pattern = r'\(([^,]+),\s*([a-zA-Z0-9_]+)\)'
        
        resolved_text = text
        used_bib_ids = set()
        
        def replace_citation(match):
            ref_text = match.group(1).strip()
            chunk_id = match.group(2).strip()
            
            # Try to find bib_id from chunk
            bib_id = chunk_to_bib.get(chunk_id)
            
            if not bib_id:
                # Try ref_text if it looks like a bib_id
                if ref_text and ref_text != "UNVERIFIED_REFERENCE":
                    bib_id = ref_text
            
            if bib_id:
                bib_entry = self.get_bib_entry(bib_id)
                if bib_entry:
                    used_bib_ids.add(bib_id)
                    return self.format_apa_inline(bib_entry)
            
            # Fallback: Extract author and year from source filename
            source_file = chunk_to_source.get(chunk_id, "")
            fallback_cite = self._extract_citation_from_filename(source_file)
            return fallback_cite
        
        resolved_text = re.sub(citation_pattern, replace_citation, resolved_text)
        
        # Also fix citations that got mangled by LLM, like:
        # (Source, n.d.), (Source: 2021), (Source: author), (Unknown, Year)
        bad_patterns = [
            r'\(Source,\s*n\.d\.\)',  # (Source, n.d.)
            r'\((?:Source|source)[:\s]+([^)]+)\)',  # (Source: anything)
            r'\(Unknown,\s*\d{4}\)',  # (Unknown, 2021)
            r'\(Author,\s*\d{4}\)',  # (Author, 2021)
            r'\(Author,\s*n\.d\.\)',  # (Author, n.d.)
        ]
        
        # Build a list of valid citations from chunks to cycle through
        valid_citations = []
        for chunk in chunks:
            if chunk.bib_id:
                entry = self.get_bib_entry(chunk.bib_id)
                if entry:
                    cite = self.format_apa_inline(entry)
                    if cite not in valid_citations:
                        valid_citations.append(cite)
            else:
                cite = self._extract_citation_from_filename(chunk.source_file)
                if cite not in valid_citations and cite != "(Source, n.d.)":
                    valid_citations.append(cite)
        
        # If we have valid citations, cycle through them for replacements
        if valid_citations:
            citation_index = [0]  # Use list for mutable closure
            
            def cycle_citation(match):
                cite = valid_citations[citation_index[0] % len(valid_citations)]
                citation_index[0] += 1
                return cite
            
            # Apply all bad pattern fixes
            for pattern in bad_patterns:
                resolved_text = re.sub(pattern, cycle_citation, resolved_text)
        
        # Build reference list
        references = []
        for bib_id in sorted(used_bib_ids):
            entry = self.get_bib_entry(bib_id)
            if entry:
                references.append(self.format_apa_reference(entry))
        
        return resolved_text, references
    
    def _extract_citation_from_filename(self, filename: str) -> str:
        """
        Extract author and year from filename for fallback citation.
        
        Patterns handled:
        - Smith2020_DeepLearning.pdf -> (Smith, 2020)
        - Smith_Jones_2020_Title.pdf -> (Smith & Jones, 2020)
        - Liao_et_al_2021.pdf -> (Liao et al., 2021)
        - DeepLearning2021.pdf -> (Author, 2021)
        """
        import re
        
        # Remove extension and underscores
        name = re.sub(r'\.[^.]+$', '', filename)
        name = name.replace('_', ' ').replace('-', ' ')
        
        # Try to find year
        year_match = re.search(r'(19\d{2}|20\d{2})', name)
        year = year_match.group(1) if year_match else None
        
        # Try to find author patterns
        # Pattern: AuthorName followed by year or space
        authors = []
        
        # First try "et al" pattern
        et_al_match = re.search(r'([A-Z][a-z]+)\s+et\s+al', name, re.IGNORECASE)
        if et_al_match:
            if year:
                return f"({et_al_match.group(1)} et al., {year})"
            return f"({et_al_match.group(1)} et al., n.d.)"
        
        # Try to find author names (capitalized words before year)
        if year:
            before_year = name[:name.find(year)]
            author_matches = re.findall(r'([A-Z][a-z]+)', before_year)
            # Filter out common non-author words
            non_authors = {'Deep', 'Learning', 'Neural', 'Network', 'Machine', 'Doc', 'Paper', 'Research'}
            authors = [a for a in author_matches if a not in non_authors]
        
        if authors and year:
            if len(authors) == 1:
                return f"({authors[0]}, {year})"
            elif len(authors) == 2:
                return f"({authors[0]} & {authors[1]}, {year})"
            else:
                return f"({authors[0]} et al., {year})"
        elif year:
            return f"(Source, {year})"
        else:
            return "(Source, n.d.)"
    
    def build_source_info_for_llm(self, chunks: List[RetrievedChunk]) -> str:
        """
        Build source reference information for the LLM prompt.
        Uses proper APA citations when available, or extracts from filename.
        """
        source_lines = []
        
        for chunk in chunks:
            if chunk.bib_id:
                bib_entry = self.get_bib_entry(chunk.bib_id)
                if bib_entry:
                    apa_cite = self.format_apa_inline(bib_entry)
                    source_lines.append(
                        f"- Source [{chunk.chunk_id}]: Cite as {apa_cite}"
                    )
                    continue
            
            # No bib_id or entry not found - extract from filename
            fallback_cite = self._extract_citation_from_filename(chunk.source_file)
            source_lines.append(
                f"- Source [{chunk.chunk_id}]: Cite as {fallback_cite}"
            )
        
        return "\n".join(source_lines)


# Singleton instance
_citation_service: Optional[CitationService] = None


def get_citation_service() -> CitationService:
    """Get or create the citation service singleton"""
    global _citation_service
    if _citation_service is None:
        _citation_service = CitationService()
    return _citation_service
