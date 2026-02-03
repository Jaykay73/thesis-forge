"""
Routers package initialization
"""

from .thesis import router as thesis_router
from .documents import router as documents_router
from .bibliography import router as bibliography_router

__all__ = [
    "thesis_router",
    "documents_router",
    "bibliography_router"
]
