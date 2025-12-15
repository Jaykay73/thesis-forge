"""
Database setup and ORM for BibDB and Artifacts
Uses SQLite with aiosqlite for async operations
"""

import json
import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path
from contextlib import contextmanager

from .schemas import BibDBEntry, Artifact, ArtifactType, VerificationResult


# Database file path
DB_PATH = Path("thesisforge.db")


def init_db(db_path: Path = DB_PATH) -> None:
    """Initialize the database with required tables"""
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # Bibliography table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bibliography (
            bib_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            authors TEXT NOT NULL,
            year INTEGER NOT NULL,
            venue TEXT,
            doi TEXT,
            verified INTEGER DEFAULT 0,
            abstract TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Artifacts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS artifacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            artifact_id TEXT UNIQUE NOT NULL,
            artifact_type TEXT NOT NULL,
            agent TEXT NOT NULL,
            task_id TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            payload TEXT NOT NULL,
            retrieved_chunk_ids TEXT,
            provenance_summaries TEXT,
            verification_results TEXT,
            plagiarism_scores TEXT,
            generated_text TEXT
        )
    """)
    
    # Documents table (for tracking uploaded documents)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            chunk_count INTEGER DEFAULT 0,
            bib_id TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (bib_id) REFERENCES bibliography(bib_id)
        )
    """)
    
    # Summary memory store (for hierarchical summarization)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS summary_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id TEXT NOT NULL,
            level INTEGER DEFAULT 0,
            summary TEXT NOT NULL,
            chunk_ids TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_task ON artifacts(task_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_type ON artifacts(artifact_type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_summary_doc ON summary_memory(document_id)")
    
    conn.commit()
    conn.close()


@contextmanager
def get_db(db_path: Path = DB_PATH):
    """Context manager for database connections"""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


class BibliographyDB:
    """Database operations for bibliography entries"""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
    
    def add(self, entry: BibDBEntry) -> bool:
        """Add a bibliography entry"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO bibliography (bib_id, title, authors, year, venue, doi, verified, abstract)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entry.bib_id,
                    entry.title,
                    json.dumps(entry.authors),
                    entry.year,
                    entry.venue,
                    entry.doi,
                    1 if entry.verified else 0,
                    entry.abstract
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get(self, bib_id: str) -> Optional[BibDBEntry]:
        """Get a bibliography entry by ID"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bibliography WHERE bib_id = ?", (bib_id,))
            row = cursor.fetchone()
            if row:
                return BibDBEntry(
                    bib_id=row["bib_id"],
                    title=row["title"],
                    authors=json.loads(row["authors"]),
                    year=row["year"],
                    venue=row["venue"],
                    doi=row["doi"],
                    verified=bool(row["verified"]),
                    abstract=row["abstract"]
                )
            return None
    
    def list_all(self) -> List[BibDBEntry]:
        """List all bibliography entries"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bibliography ORDER BY year DESC")
            rows = cursor.fetchall()
            return [
                BibDBEntry(
                    bib_id=row["bib_id"],
                    title=row["title"],
                    authors=json.loads(row["authors"]),
                    year=row["year"],
                    venue=row["venue"],
                    doi=row["doi"],
                    verified=bool(row["verified"]),
                    abstract=row["abstract"]
                )
                for row in rows
            ]
    
    def update(self, entry: BibDBEntry) -> bool:
        """Update a bibliography entry"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE bibliography SET
                    title = ?, authors = ?, year = ?, venue = ?, doi = ?, verified = ?, abstract = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE bib_id = ?
            """, (
                entry.title,
                json.dumps(entry.authors),
                entry.year,
                entry.venue,
                entry.doi,
                1 if entry.verified else 0,
                entry.abstract,
                entry.bib_id
            ))
            conn.commit()
            return cursor.rowcount > 0
    
    def delete(self, bib_id: str) -> bool:
        """Delete a bibliography entry"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM bibliography WHERE bib_id = ?", (bib_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    def search(self, query: str) -> List[BibDBEntry]:
        """Search bibliography entries by title or author"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM bibliography 
                WHERE title LIKE ? OR authors LIKE ?
                ORDER BY year DESC
            """, (f"%{query}%", f"%{query}%"))
            rows = cursor.fetchall()
            return [
                BibDBEntry(
                    bib_id=row["bib_id"],
                    title=row["title"],
                    authors=json.loads(row["authors"]),
                    year=row["year"],
                    venue=row["venue"],
                    doi=row["doi"],
                    verified=bool(row["verified"]),
                    abstract=row["abstract"]
                )
                for row in rows
            ]


class ArtifactDB:
    """Database operations for artifacts"""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
    
    def save(self, artifact: Artifact) -> str:
        """Save an artifact and return its ID"""
        import uuid
        artifact_id = f"art_{uuid.uuid4().hex[:12]}"
        
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO artifacts (
                    artifact_id, artifact_type, agent, task_id, timestamp,
                    payload, retrieved_chunk_ids, provenance_summaries,
                    verification_results, plagiarism_scores, generated_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                artifact_id,
                artifact.artifact_type.value,
                artifact.agent,
                artifact.task_id,
                artifact.timestamp.isoformat(),
                json.dumps(artifact.payload),
                json.dumps(artifact.retrieved_chunk_ids),
                json.dumps(artifact.provenance_summaries),
                json.dumps([vr.model_dump() for vr in artifact.verification_results]),
                json.dumps(artifact.plagiarism_scores),
                artifact.generated_text
            ))
            conn.commit()
            return artifact_id
    
    def get(self, artifact_id: str) -> Optional[Artifact]:
        """Get an artifact by ID"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM artifacts WHERE artifact_id = ?", (artifact_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_artifact(row)
            return None
    
    def get_by_task(self, task_id: str) -> List[Artifact]:
        """Get all artifacts for a task"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM artifacts WHERE task_id = ? ORDER BY timestamp",
                (task_id,)
            )
            return [self._row_to_artifact(row) for row in cursor.fetchall()]
    
    def _row_to_artifact(self, row) -> Artifact:
        """Convert database row to Artifact object"""
        verification_results = []
        try:
            vr_data = json.loads(row["verification_results"] or "[]")
            verification_results = [VerificationResult(**vr) for vr in vr_data]
        except:
            pass
        
        return Artifact(
            artifact_type=ArtifactType(row["artifact_type"]),
            agent=row["agent"],
            task_id=row["task_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            payload=json.loads(row["payload"]),
            retrieved_chunk_ids=json.loads(row["retrieved_chunk_ids"] or "[]"),
            provenance_summaries=json.loads(row["provenance_summaries"] or "[]"),
            verification_results=verification_results,
            plagiarism_scores=json.loads(row["plagiarism_scores"] or "{}"),
            generated_text=row["generated_text"]
        )


class DocumentDB:
    """Database operations for tracked documents"""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
    
    def add(self, document_id: str, filename: str, chunk_count: int, bib_id: Optional[str] = None) -> bool:
        """Register an uploaded document"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO documents (document_id, filename, chunk_count, bib_id)
                    VALUES (?, ?, ?, ?)
                """, (document_id, filename, chunk_count, bib_id))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def list_all(self) -> List[Dict[str, Any]]:
        """List all registered documents"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents ORDER BY uploaded_at DESC")
            return [dict(row) for row in cursor.fetchall()]
    
    def delete(self, document_id: str) -> bool:
        """Remove a document record"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM documents WHERE document_id = ?", (document_id,))
            conn.commit()
            return cursor.rowcount > 0


class SummaryMemoryDB:
    """Database operations for hierarchical summary memory"""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
    
    def save_summary(self, document_id: str, summary: str, chunk_ids: List[str], level: int = 0) -> int:
        """Save a summary at a given hierarchy level"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO summary_memory (document_id, level, summary, chunk_ids)
                VALUES (?, ?, ?, ?)
            """, (document_id, level, summary, json.dumps(chunk_ids)))
            conn.commit()
            return cursor.lastrowid
    
    def get_summaries(self, document_id: str, level: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get summaries for a document, optionally filtered by level"""
        with get_db(self.db_path) as conn:
            cursor = conn.cursor()
            if level is not None:
                cursor.execute(
                    "SELECT * FROM summary_memory WHERE document_id = ? AND level = ?",
                    (document_id, level)
                )
            else:
                cursor.execute(
                    "SELECT * FROM summary_memory WHERE document_id = ? ORDER BY level",
                    (document_id,)
                )
            return [
                {
                    "id": row["id"],
                    "document_id": row["document_id"],
                    "level": row["level"],
                    "summary": row["summary"],
                    "chunk_ids": json.loads(row["chunk_ids"] or "[]")
                }
                for row in cursor.fetchall()
            ]
