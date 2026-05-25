"""RAGAnything adapter: initialization, parse, and insert operations."""

from __future__ import annotations

import os
from functools import partial
from pathlib import Path
from typing import Any

from lightrag.llm.openai import openai_complete_if_cache, openai_embed
from lightrag.utils import EmbeddingFunc
from raganything import RAGAnything, RAGAnythingConfig


class RAGAnythingAdapter:
    """Encapsulates RAGAnything setup, parse, insert, and query."""

    def __init__(self, working_dir: str | Path = "data/radar/rag_storage"):
        self.working_dir = Path(working_dir)

        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        api_base = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com") + "/v1"
        if api_base.endswith("//v1"):
            api_base = api_base.replace("//v1", "/v1")

        llm_model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

        def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
            return openai_complete_if_cache(
                llm_model, prompt,
                system_prompt=system_prompt,
                history_messages=history_messages,
                api_key=api_key,
                base_url=api_base,
                **kwargs,
            )

        vision_model_func = llm_model_func  # DeepSeek handles both

        embedding_func = EmbeddingFunc(
            embedding_dim=3072,
            max_token_size=8192,
            func=partial(
                openai_embed.func,
                model="text-embedding-3-large",
                api_key=api_key,
                base_url=api_base,
            ),
        )

        config = RAGAnythingConfig(
            working_dir=str(self.working_dir),
            parser="mineru",
            parse_method="auto",
            enable_image_processing=True,
            enable_table_processing=True,
            enable_equation_processing=True,
        )

        self._rag = RAGAnything(
            config=config,
            llm_model_func=llm_model_func,
            vision_model_func=vision_model_func,
            embedding_func=embedding_func,
        )

    @property
    def rag(self) -> RAGAnything:
        return self._rag

    async def parse_only(self, file_path: str, output_dir: str) -> None:
        """Parse document to markdown without RAG insertion."""
        await self._rag.parse_document(
            file_path=file_path,
            output_dir=output_dir,
            parse_method="auto",
        )

    async def process_complete(self, file_path: str, output_dir: str = "") -> None:
        """Parse + multimodal processing + RAG insert (full pipeline)."""
        await self._rag.process_document_complete(
            file_path=file_path,
            output_dir=output_dir or str(Path(file_path).parent),
            parse_method="auto",
        )

    async def insert_document(self, file_path: str, doc_id: str = "") -> None:
        """Insert an already-parsed document into the knowledge base."""
        await self._rag.insert_content_list(
            content_list=[],  # Will be auto-loaded from parsed content
            file_path=file_path,
            doc_id=doc_id,
        )

    async def search(self, query: str, mode: str = "hybrid") -> str:
        """Search the knowledge base."""
        try:
            result = await self._rag.aquery(query, mode=mode)
            return str(result) if result else ""
        except Exception as e:
            return f"RAG search error: {e}"
