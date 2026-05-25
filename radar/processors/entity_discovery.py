"""Auto-discover entities from mentioned_* fields in extracted content."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from crawl4ai import (
    AsyncWebCrawler,
    CrawlerRunConfig,
    LLMExtractionStrategy,
    LLMConfig,
    CacheMode,
)

from radar.processors.prompts import PROJECT_EXTRACTION, MODEL_EXTRACTION, DATASET_EXTRACTION

if TYPE_CHECKING:
    from radar.storage.file_store import FileStore
    from radar.types import ProcessedItem


class EntityDiscovery:
    """Discover and crawl new projects/models/datasets mentioned in blog/paper extractions."""

    def __init__(self, store: FileStore):
        self.store = store

    async def discover_from_item(self, item: ProcessedItem) -> list[dict]:
        """Check mentioned_* fields and crawl new entities. Returns list of entity dicts."""
        results = []

        for name in item.extracted.mentioned_projects:
            entity = await self._lookup_and_crawl(name, "project", PROJECT_EXTRACTION)
            if entity:
                results.append(entity)

        for name in item.extracted.mentioned_models:
            entity = await self._lookup_and_crawl(name, "model", MODEL_EXTRACTION)
            if entity:
                results.append(entity)

        return results

    async def _lookup_and_crawl(
        self, name: str, entity_type: str, prompt: str,
    ) -> dict | None:
        """Try to crawl a single entity. Returns entity dict or None."""
        # First check if we already know it
        existing = self._lookup_existing(name, entity_type)
        if existing:
            return None

        # Try to find a URL via GitHub search or web
        url = await self._search_url(name, entity_type)
        if not url:
            return None

        # Crawl with LLM extraction
        try:
            strategy = LLMExtractionStrategy(
                llm_config=LLMConfig(
                    provider="deepseek/deepseek-chat",
                    api_token="env:DEEPSEEK_API_KEY",
                ),
                instruction=prompt,
                extraction_type="schema",
                extra_args={"temperature": 0, "max_tokens": 1000},
            )
            config = CrawlerRunConfig(
                extraction_strategy=strategy,
                page_timeout=30000,
                cache_mode=CacheMode.ENABLED,
            )

            async with AsyncWebCrawler() as crawler:
                result = await crawler.arun(url=url, config=config)
                if result.success and result.extracted_content:
                    import json
                    entity = json.loads(result.extracted_content)
                    entity["url"] = url
                    entity["type"] = entity_type
                    return entity
        except Exception:
            pass

        return None

    def _lookup_existing(self, name: str, entity_type: str) -> dict | None:
        """Check if entity already exists in processed data."""
        all_processed = self.store.read_all_processed(days=90)
        items = all_processed.get(f"{entity_type}s", [])
        for item in items:
            if item.get("name", "").lower() == name.lower():
                return item
        return None

    async def _search_url(self, name: str, entity_type: str) -> str | None:
        """Search for entity URL. Prioritizes HuggingFace for models/datasets, GitHub for projects."""
        import urllib.parse

        if entity_type in ("model", "dataset"):
            encoded = urllib.parse.quote(name)
            return f"https://huggingface.co/{encoded}"

        if entity_type == "project":
            # Try GitHub search
            encoded = urllib.parse.quote(name)
            return f"https://github.com/search?q={encoded}&type=repositories"

        return None
