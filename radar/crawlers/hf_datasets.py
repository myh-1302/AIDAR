"""HuggingFace Datasets API crawler (Mode A). Fetches trending datasets via HF API."""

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
from radar.processors.prompts import DATASET_EXTRACTION
from radar.storage.state_manager import StateManager

if TYPE_CHECKING:
    from radar.storage.file_store import FileStore


class HFDatasetsCrawler(BaseCrawler):
    """Crawl HuggingFace trending datasets via API + Crawl4AI for details."""

    content_type = "dataset"

    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        items: list[ProcessedItem] = []

        datasets = await self._fetch_trending_datasets(limit=20)
        if not datasets:
            return items

        extraction = LLMExtractionStrategy(
            llm_config=LLMConfig(
                provider="deepseek/deepseek-chat",
                api_token="env:DEEPSEEK_API_KEY",
            ),
            instruction=DATASET_EXTRACTION,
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
        for ds in datasets:
            ds_id = ds.get("id", "")
            if ds_id:
                urls.append(f"https://huggingface.co/datasets/{ds_id}")

        if not urls:
            return items

        async with AsyncWebCrawler() as crawler:
            results = await crawler.arun_many(urls=urls, config=config)

        today = date.today().isoformat()

        for i, result in enumerate(results):
            if not result.success:
                continue

            ds_data = datasets[i] if i < len(datasets) else {}
            ds_id = ds_data.get("id", "")

            if not self.state.is_new(f"dataset:{ds_id}"):
                continue

            extracted = self._parse_json(result.extracted_content)

            self.state.mark_seen(f"dataset:{ds_id}")

            item = ProcessedItem(
                id=f"dataset:{ds_id}",
                type="dataset",
                title=extracted.get("name", ds_id),
                url=f"https://huggingface.co/datasets/{ds_id}",
                source_name=source.name,
                date=today,
                extracted=ExtractedFields(
                    summary=extracted.get("description", ""),
                    tags=extracted.get("tasks", []) + extracted.get("modality", []),
                ),
                raw={
                    "size": extracted.get("size", ""),
                    "format": extracted.get("format", ""),
                    "tasks": extracted.get("tasks", []),
                    "languages": extracted.get("languages", []),
                    "license": extracted.get("license", ""),
                },
            )
            items.append(item)

        return items

    async def _fetch_trending_datasets(self, limit: int = 20) -> list[dict]:
        """Fetch trending datasets from HuggingFace API."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"https://huggingface.co/api/datasets?sort=trending&limit={limit}",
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
