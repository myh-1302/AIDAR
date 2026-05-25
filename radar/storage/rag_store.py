"""RAGAnything wrapper for querying the knowledge base."""

import asyncio
from typing import Any

from raganything import RAGAnything


class RAGStore:
    """Thin wrapper around RAGAnything for query operations."""

    def __init__(self, rag: RAGAnything):
        self._rag = rag

    async def search(self, query: str, mode: str = "hybrid") -> str:
        """Search the knowledge base and return results as text."""
        try:
            result = await self._rag.aquery(query, mode=mode)
            return str(result) if result else ""
        except Exception as e:
            return f"RAG search error: {e}"

    def search_sync(self, query: str, mode: str = "hybrid") -> str:
        """Synchronous wrapper for search."""
        return self._rag.query(query, mode=mode)

    async def search_vlm_enhanced(self, query: str) -> str:
        """Search with VLM-enhanced multimodal retrieval."""
        try:
            result = await self._rag.aquery_vlm_enhanced(query)
            return str(result) if result else ""
        except Exception as e:
            return f"RAG VLM search error: {e}"

    @property
    def rag(self) -> RAGAnything:
        return self._rag
