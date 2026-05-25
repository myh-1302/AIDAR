"""Blog crawler: feedparser RSS → Crawl4AI arun_many + LLMExtractionStrategy (Mode A)."""

from __future__ import annotations

import hashlib
from datetime import date
from typing import TYPE_CHECKING

import feedparser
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
from radar.processors.prompts import blog_prompt
from radar.storage.state_manager import StateManager


class BlogCrawler(BaseCrawler):
    """Crawl blog RSS feeds: feedparser → Crawl4AI arun_many + LLM extraction."""

    content_type = "blog"

    def __init__(self, store, state):
        super().__init__(store, state)

    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        items: list[ProcessedItem] = []

        rss_url = self._get_rss_url(source)
        if not rss_url:
            return items

        # Parse RSS feed
        feed = feedparser.parse(rss_url)
        entries = feed.entries[:20]  # Limit to 20 newest

        if not entries:
            return items

        # Filter new entries
        new_entries = []
        for entry in entries:
            item_id = entry.get("id") or entry.get("link", "")
            item_url = entry.get("link", "")
            content_hash = StateManager.content_hash(
                entry.get("title", "") + entry.get("summary", "")
            )
            if self.state.is_new(item_id, item_url, content_hash):
                new_entries.append(entry)

        if not new_entries:
            return items

        # Build extraction strategy
        extraction = LLMExtractionStrategy(
            llm_config=LLMConfig(
                provider="deepseek/deepseek-chat",
                api_token="env:DEEPSEEK_API_KEY",
            ),
            instruction=blog_prompt(
                title="{title}",
                source_name=source.name,
                date="{date}",
            ),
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

        urls = [e.get("link", "") for e in new_entries if e.get("link")]
        if not urls:
            return items

        async with AsyncWebCrawler() as crawler:
            results = await crawler.arun_many(urls=urls, config=config)

        for i, result in enumerate(results):
            if not result.success:
                continue

            entry = new_entries[i] if i < len(new_entries) else None
            if not entry:
                continue

            item_id = entry.get("id") or entry.get("link", "")
            item_url = entry.get("link", "")
            title = entry.get("title", "")
            pub_date = self._parse_date(entry)

            # Record raw markdown
            source_slug = source.name.lower().replace(" ", "_")
            clean_md = self.clean_markdown(result.markdown or "")
            self.store.write_raw_md(source_slug, pub_date, clean_md)

            # Parse extracted content
            extracted = self._parse_extracted(result.extracted_content)
            extracted["summary"] = extracted.get("summary", entry.get("summary", ""))

            # Record as seen
            content_hash = StateManager.content_hash(title + (result.markdown or ""))
            self.state.mark_seen(item_id, item_url, content_hash)

            item = ProcessedItem(
                id=f"blog:{source_slug}:{content_hash}",
                type="blog",
                title=title,
                url=item_url,
                source_name=source.name,
                date=pub_date,
                extracted=ExtractedFields(
                    summary=extracted.get("summary", ""),
                    tags=extracted.get("tags", []),
                    mentioned_projects=extracted.get("mentioned_projects", []),
                    mentioned_models=extracted.get("mentioned_models", []),
                    mentioned_people=extracted.get("mentioned_people", []),
                    mentioned_orgs=extracted.get("mentioned_orgs", []),
                ),
                raw_md_path=str(self.store.raw_dir / "sources" / source_slug / f"{pub_date}.md"),
            )
            items.append(item)

        return items

    def _get_rss_url(self, source: SourceConfig) -> str | None:
        """Extract RSS URL from source config."""
        if source.channel and source.channel.platform == "rss":
            return source.channel.url
        for ch in source.channels:
            if ch.platform == "rss" and ch.url:
                return ch.url
        return None

    @staticmethod
    def _parse_date(entry) -> str:
        """Parse date from feed entry."""
        from time import mktime
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            try:
                return date(*entry.published_parsed[:3]).isoformat()
            except Exception:
                pass
        if hasattr(entry, "updated_parsed") and entry.updated_parsed:
            try:
                return date(*entry.updated_parsed[:3]).isoformat()
            except Exception:
                pass
        return date.today().isoformat()

    @staticmethod
    def _parse_extracted(raw) -> dict:
        """Parse extracted_content from Crawl4AI result. Handles list responses by taking first element."""
        import json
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


