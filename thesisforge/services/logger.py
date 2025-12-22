"""
Pipeline Logger - Rich terminal output for ThesisForge pipeline stages
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum


class LogLevel(Enum):
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    DEBUG = "DEBUG"


class PipelineLogger:
    """
    Rich terminal logger for ThesisForge pipeline.
    Provides clear, formatted output showing what's happening at each stage.
    """
    
    # ANSI color codes for terminal output
    COLORS = {
        "RESET": "\033[0m",
        "BOLD": "\033[1m",
        "DIM": "\033[2m",
        
        # Foreground colors
        "RED": "\033[91m",
        "GREEN": "\033[92m",
        "YELLOW": "\033[93m",
        "BLUE": "\033[94m",
        "MAGENTA": "\033[95m",
        "CYAN": "\033[96m",
        "WHITE": "\033[97m",
        
        # Background colors
        "BG_BLUE": "\033[44m",
        "BG_GREEN": "\033[42m",
        "BG_YELLOW": "\033[43m",
        "BG_RED": "\033[41m",
    }
    
    AGENT_ICONS = {
        "Orchestrator": "🎯",
        "Planner": "📋",
        "Retriever": "🔍",
        "Writer": "✍️",
        "Verifier": "✅",
        "Paraphraser": "🔄",
        "Evaluator": "📊",
    }
    
    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.start_time: Optional[datetime] = None
        self.section_start_time: Optional[datetime] = None
    
    def _c(self, text: str, *colors: str) -> str:
        """Apply colors to text"""
        color_codes = "".join(self.COLORS.get(c, "") for c in colors)
        return f"{color_codes}{text}{self.COLORS['RESET']}"
    
    def _timestamp(self) -> str:
        """Get current timestamp"""
        return datetime.now().strftime("%H:%M:%S")
    
    def _elapsed(self) -> str:
        """Get elapsed time since start"""
        if self.start_time:
            elapsed = (datetime.now() - self.start_time).total_seconds()
            return f"[{elapsed:.1f}s]"
        return ""
    
    def header(self, title: str) -> None:
        """Print a major header"""
        print()
        print(self._c("=" * 70, "BLUE", "BOLD"))
        print(self._c(f"  🚀 {title}", "CYAN", "BOLD"))
        print(self._c("=" * 70, "BLUE", "BOLD"))
        print()
        self.start_time = datetime.now()
    
    def section(self, agent: str, message: str) -> None:
        """Print section header for agent"""
        icon = self.AGENT_ICONS.get(agent, "▶")
        print()
        print(self._c(f"{'─' * 50}", "DIM"))
        print(f"{self._c(self._timestamp(), 'DIM')} {icon} {self._c(agent, 'MAGENTA', 'BOLD')}: {message}")
        print(self._c(f"{'─' * 50}", "DIM"))
        self.section_start_time = datetime.now()
    
    def info(self, agent: str, message: str, **details) -> None:
        """Log info message"""
        icon = self.AGENT_ICONS.get(agent, "ℹ")
        print(f"{self._c(self._timestamp(), 'DIM')} {icon} {self._c(message, 'WHITE')}")
        for key, value in details.items():
            print(f"    {self._c('•', 'CYAN')} {key}: {self._c(str(value), 'YELLOW')}")
    
    def success(self, agent: str, message: str, **details) -> None:
        """Log success message"""
        icon = self.AGENT_ICONS.get(agent, "✓")
        print(f"{self._c(self._timestamp(), 'DIM')} {self._c('✓', 'GREEN')} {self._c(message, 'GREEN')}")
        for key, value in details.items():
            print(f"    {self._c('•', 'GREEN')} {key}: {self._c(str(value), 'YELLOW')}")
    
    def warning(self, agent: str, message: str, **details) -> None:
        """Log warning message"""
        print(f"{self._c(self._timestamp(), 'DIM')} {self._c('⚠', 'YELLOW')} {self._c(message, 'YELLOW')}")
        for key, value in details.items():
            print(f"    {self._c('•', 'YELLOW')} {key}: {self._c(str(value), 'WHITE')}")
    
    def error(self, agent: str, message: str, **details) -> None:
        """Log error message"""
        print(f"{self._c(self._timestamp(), 'DIM')} {self._c('✗', 'RED')} {self._c(message, 'RED', 'BOLD')}")
        for key, value in details.items():
            print(f"    {self._c('•', 'RED')} {key}: {self._c(str(value), 'WHITE')}")
    
    def stats(self, title: str, stats: Dict[str, Any]) -> None:
        """Display a stats box"""
        print()
        print(f"  {self._c('┌─', 'CYAN')} {self._c(title, 'CYAN', 'BOLD')}")
        for key, value in stats.items():
            print(f"  {self._c('│', 'CYAN')} {key}: {self._c(str(value), 'YELLOW', 'BOLD')}")
        print(f"  {self._c('└─', 'CYAN')}")
    
    def progress(self, current: int, total: int, label: str = "") -> None:
        """Display progress bar"""
        width = 30
        filled = int((current / max(total, 1)) * width)
        bar = "█" * filled + "░" * (width - filled)
        pct = (current / max(total, 1)) * 100
        print(f"  {self._c(bar, 'BLUE')} {pct:.0f}% {label}")
    
    def chunks_retrieved(self, raw_count: int, after_rerank: int, unique_sources: int) -> None:
        """Log chunk retrieval stats"""
        print()
        print(f"  {self._c('📦 RETRIEVAL STATS', 'CYAN', 'BOLD')}")
        print(f"  {self._c('│', 'CYAN')} Raw chunks from Pinecone: {self._c(str(raw_count), 'YELLOW', 'BOLD')}")
        print(f"  {self._c('│', 'CYAN')} After re-ranking: {self._c(str(after_rerank), 'YELLOW', 'BOLD')}")
        print(f"  {self._c('│', 'CYAN')} Unique sources: {self._c(str(unique_sources), 'GREEN', 'BOLD')}")
        print(f"  {self._c('└─', 'CYAN')}")
    
    def sources_list(self, sources: List[str]) -> None:
        """Display list of sources"""
        print()
        print(f"  {self._c('📚 SOURCES USED', 'CYAN', 'BOLD')}")
        for i, source in enumerate(sources[:10], 1):
            # Truncate long filenames
            display_name = source if len(source) < 50 else f"...{source[-47:]}"
            print(f"  {self._c('│', 'CYAN')} {i}. {display_name}")
        if len(sources) > 10:
            print(f"  {self._c('│', 'CYAN')} ... and {len(sources) - 10} more")
        print(f"  {self._c('└─', 'CYAN')}")
    
    def writing_stats(self, word_count: int, citation_count: int, section: str) -> None:
        """Log writing stats"""
        print()
        print(f"  {self._c('✍️  WRITING STATS', 'MAGENTA', 'BOLD')}")
        print(f"  {self._c('│', 'MAGENTA')} Section: {self._c(section, 'WHITE', 'BOLD')}")
        print(f"  {self._c('│', 'MAGENTA')} Words generated: {self._c(str(word_count), 'YELLOW', 'BOLD')}")
        print(f"  {self._c('│', 'MAGENTA')} Citations inserted: {self._c(str(citation_count), 'GREEN', 'BOLD')}")
        print(f"  {self._c('└─', 'MAGENTA')}")
    
    def verification_stats(self, verified: int, unverified: int, total_claims: int) -> None:
        """Log verification stats"""
        print()
        pct = (verified / max(total_claims, 1)) * 100
        color = 'GREEN' if pct >= 80 else 'YELLOW' if pct >= 60 else 'RED'
        print(f"  {self._c('✅ VERIFICATION', 'GREEN', 'BOLD')}")
        print(f"  {self._c('│', 'GREEN')} Total claims: {self._c(str(total_claims), 'WHITE')}")
        print(f"  {self._c('│', 'GREEN')} Verified: {self._c(str(verified), 'GREEN', 'BOLD')}")
        print(f"  {self._c('│', 'GREEN')} Unverified: {self._c(str(unverified), 'YELLOW')}")
        print(f"  {self._c('│', 'GREEN')} Verification rate: {self._c(f'{pct:.1f}%', color, 'BOLD')}")
        print(f"  {self._c('└─', 'GREEN')}")
    
    def plagiarism_stats(self, score: float, rewritten: bool) -> None:
        """Log plagiarism check stats"""
        print()
        color = 'GREEN' if score < 0.3 else 'YELLOW' if score < 0.5 else 'RED'
        status = "✓ PASSED" if score < 0.4 else "⚠ REWRITTEN" if rewritten else "✗ BLOCKED"
        print(f"  {self._c('🔄 PLAGIARISM CHECK', 'BLUE', 'BOLD')}")
        print(f"  {self._c('│', 'BLUE')} Overlap score: {self._c(f'{score:.1%}', color, 'BOLD')}")
        print(f"  {self._c('│', 'BLUE')} Status: {self._c(status, color)}")
        print(f"  {self._c('└─', 'BLUE')}")
    
    def quality_score(self, grade: str, metrics: Dict[str, float]) -> None:
        """Display quality evaluation"""
        print()
        grade_colors = {'A': 'GREEN', 'B': 'CYAN', 'C': 'YELLOW', 'D': 'RED', 'F': 'RED'}
        grade_color = grade_colors.get(grade[0] if grade else 'C', 'WHITE')
        
        print(f"  {self._c('📊 QUALITY EVALUATION', 'CYAN', 'BOLD')}")
        print(f"  {self._c('│', 'CYAN')} Overall Grade: {self._c(grade, grade_color, 'BOLD')}")
        for metric, value in metrics.items():
            bar_len = int(value * 10)
            bar = "█" * bar_len + "░" * (10 - bar_len)
            print(f"  {self._c('│', 'CYAN')} {metric}: {bar} {value:.2f}")
        print(f"  {self._c('└─', 'CYAN')}")
    
    def data_gap(self, section: str, found: int, required: int, missing_topics: List[str]) -> None:
        """Log data gap warning"""
        print()
        print(f"  {self._c('⚠️  DATA GAP DETECTED', 'YELLOW', 'BOLD')}")
        print(f"  {self._c('│', 'YELLOW')} Section: {self._c(section, 'WHITE')}")
        print(f"  {self._c('│', 'YELLOW')} Found: {self._c(str(found), 'RED')} / Required: {self._c(str(required), 'GREEN')}")
        print(f"  {self._c('│', 'YELLOW')} Missing topics:")
        for topic in missing_topics[:5]:
            print(f"  {self._c('│', 'YELLOW')}   • {topic}")
        print(f"  {self._c('└─', 'YELLOW')}")
    
    def complete(self, success: bool, sections_completed: int, total_words: int) -> None:
        """Log pipeline completion"""
        elapsed = ""
        if self.start_time:
            elapsed = f" in {(datetime.now() - self.start_time).total_seconds():.1f}s"
        
        print()
        if success:
            print(self._c("=" * 70, "GREEN", "BOLD"))
            print(f"  {self._c('✓ PIPELINE COMPLETE', 'GREEN', 'BOLD')}{elapsed}")
            print(f"  Sections: {sections_completed} | Words: {total_words}")
            print(self._c("=" * 70, "GREEN", "BOLD"))
        else:
            print(self._c("=" * 70, "YELLOW", "BOLD"))
            print(f"  {self._c('⚠ PIPELINE PARTIAL', 'YELLOW', 'BOLD')}{elapsed}")
            print(f"  Sections: {sections_completed} | Words: {total_words}")
            print(self._c("=" * 70, "YELLOW", "BOLD"))
        print()


# Singleton instance
_logger_instance: Optional[PipelineLogger] = None


def get_pipeline_logger() -> PipelineLogger:
    """Get singleton pipeline logger instance"""
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = PipelineLogger()
    return _logger_instance
