"""HuggingFace Models API crawler (Mode A). Fetches trending models via HF API."""

from __future__ import annotations

import json
from datetime import date
from typing import TYPE_CHECKING

import aiohttp
from crawl4ai import (
    AsyncWebCrawler,
    CrawlerRunConfig,
    LLMExtractionStrategy,
    LLMConfig,
    DefaultMarkdownGenerator,
    BM25ContentFilter,
    CacheMode,
)

from radar.crawlers.base import BaseCrawler
from radar.types import ProcessedItem, ExtractedFields, SourceConfig
from radar.processors.prompts import MODEL_EXTRACTION
from radar.storage.state_manager import StateManager

if TYPE_CHECKING:
    from radar.storage.file_store import FileStore


class HFModelsCrawler(BaseCrawler):
    """Crawl HuggingFace trending models via API + Crawl4AI for details."""

    content_type = "model"

    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        items: list[ProcessedItem] = []

        # Fetch trending models from HF API
        models = await self._fetch_trending_models(limit=20)
        if not models:
            return items

        extraction = LLMExtractionStrategy(
            llm_config=LLMConfig(
                provider="deepseek/deepseek-chat",
                api_token="env:DEEPSEEK_API_KEY",
            ),
            instruction=MODEL_EXTRACTION,
            extraction_type="schema",
            extra_args={"temperature": 0, "max_tokens": 1000},
        )

        config = CrawlerRunConfig(
            extraction_strategy=extraction,
            markdown_generator=DefaultMarkdownGenerator(
                content_filter=BM25ContentFilter()
            ),
            page_timeout=30000,
            cache_mode=CacheMode.ENABLED,
        )

        urls = []
        for m in models:
            model_id = m.get("id", "")
            if model_id:
                urls.append(f"https://huggingface.co/{model_id}")

        if not urls:
            return items

        async with AsyncWebCrawler() as crawler:
            results = await crawler.arun_many(urls=urls, config=config)

        today = date.today().isoformat()

        for i, result in enumerate(results):
            if not result.success:
                continue

            model_data = models[i] if i < len(models) else {}
            model_id = model_data.get("id", "")

            if not self.state.is_new(f"model:{model_id}"):
                continue

            extracted = self._parse_json(result.extracted_content)

            self.state.mark_seen(f"model:{model_id}")

            item = ProcessedItem(
                id=f"model:{model_id}",
                type="model",
                title=extracted.get("name", model_id),
                url=f"https://huggingface.co/{model_id}",
                source_name=source.name,
                date=today,
                extracted=ExtractedFields(
                    summary=extracted.get("description", ""),
                    tags=extracted.get("capabilities", []) + extracted.get("modalities", []),
                ),
                raw={
                    "provider": extracted.get("provider", ""),
                    "parameters": extracted.get("parameters", ""),
                    "architecture": extracted.get("architecture", ""),
                    "benchmarks": extracted.get("benchmarks", []),
                    "access": extracted.get("access", ""),
                    "license": extracted.get("license", ""),
                },
            )
            items.append(item)

        return items

    async def _fetch_trending_models(self, limit: int = 20) -> list[dict]:
        """Fetch trending models from HuggingFace API."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"https://huggingface.co/api/models?sort=trending&limit={limit}",
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception:
            pass
        return []

    @staticmethod
    def _parse_json(raw) -> dict:
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, list):
            return raw[0] if raw and isinstance(raw[0], dict) else {}
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return parsed[0] if parsed and isinstance(parsed[0], dict) else {}
                return parsed if isinstance(parsed, dict) else {}
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}
