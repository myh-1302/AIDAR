"""RadarEngine: orchestrates the full pipeline — crawl → extract → filter → score → digest."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

from radar.types import ProcessedItem, TierLevel
from radar.source_config import load_sources, source_to_slug
from radar.storage.file_store import FileStore
from radar.storage.state_manager import StateManager
from radar.processors.quality_filter import QualityFilter
from radar.processors.entity_discovery import EntityDiscovery
from radar.scoring import compute_score
from radar.filtering import FilterPipeline
from radar.summarizer.daily import generate_daily_digest
from radar.summarizer.topics import TopicManager
from radar.summarizer.linker import CrossLinker


# Minimum crawl intervals in hours
INTERVALS = {
    "rss": 6,
    "news": 6,
    "blog": 12,
    "social": 8,
    "paper": 24,
    "x": 8,
    "github": 24,
}


class RadarEngine:
    """Main engine coordinating crawlers, filters, scoring, and summarization."""

    def __init__(self, sources_path: str = "sources.json", data_dir: str = "data/radar"):
        self.sources_path = sources_path
        self.store = FileStore(data_dir)
        self.store.ensure_dirs()
        self.state = StateManager(self.store)
        self.filter_pipeline = FilterPipeline()
        self.quality_filter = QualityFilter(self.state)
        self.entity_discovery = EntityDiscovery(self.store)
        self.topic_manager = TopicManager(self.store)
        self.linker = CrossLinker(self.store)

    def _load_sources(self):
        """Public accessor for source loading (used by CLI force-reset)."""
        return load_sources(self.sources_path)

    async def scan(self, source_filter: str | None = None) -> dict:
        """Run a full scan of all sources (or a specific source)."""
        sources = load_sources(self.sources_path)

        if source_filter:
            sources = [
                s for s in sources
                if source_filter.lower() in s.name.lower()
                or source_filter.lower() in s.category.lower()
            ]

        all_items: list[ProcessedItem] = []
        stats = {"checked": 0, "new": 0, "skipped": 0, "sources": 0}

        for source in sources:
            slug = source_to_slug(source)
            cat = source.category or self._guess_category(source)

            # Check crawl interval
            if not self.state.should_crawl(slug, INTERVALS.get(cat, 12)):
                stats["skipped"] += 1
                continue

            stats["sources"] += 1
            items = await self._crawl_source(source, cat)
            stats["checked"] += 1

            if items:
                items = self._score_items(items, source.priority)
                stats["new"] += len(items)
                all_items.extend(items)

            self.state.record_crawl(slug)

        # Run filtering pipeline
        filtered = self.filter_pipeline.run(all_items)

        # Save processed items by type and date
        self._save_processed(filtered)

        # Generate daily digest
        digest = generate_daily_digest(
            filtered["tier1"] + filtered["tier2"],
            d=date.today().isoformat(),
            store=self.store,
        )

        # Update topics
        for item in filtered["tier1"] + filtered["tier2"]:
            topics = self.topic_manager.assign_topics(item)
            for topic in topics:
                self.topic_manager.update_topic(topic, item)

        # Build cross-references
        self.linker.build_links(filtered["tier1"] + filtered["tier2"])

        return {
            "stats": stats,
            "tier1_count": len(filtered["tier1"]),
            "tier2_count": len(filtered["tier2"]),
            "tier3_count": len(filtered["tier3"]),
            "tier4_count": len(filtered["tier4"]),
            "digest": digest,
        }

    async def _crawl_source(self, source, cat: str) -> list[ProcessedItem]:
        """Route a source to the appropriate crawler based on category."""
        print(f"  🔍 [{cat}] {source.name} ...")
        if cat == "blog":
            from radar.crawlers.rss_blog import BlogCrawler
            crawler = BlogCrawler(self.store, self.state)
            return await crawler.crawl(source)
        elif cat == "news":
            from radar.crawlers.rss_news import NewsCrawler
            crawler = NewsCrawler(self.store, self.state)
            return await crawler.crawl(source)
        elif cat == "social":
            from radar.crawlers.social import SocialCrawler
            crawler = SocialCrawler(self.store, self.state)
            return await crawler.crawl(source)
        elif cat == "paper":
            from radar.crawlers.paper import PaperCrawler
            crawler = PaperCrawler(self.store, self.state)
            return await crawler.crawl(source)
        elif cat == "model":
            from radar.crawlers.hf_models import HFModelsCrawler
            crawler = HFModelsCrawler(self.store, self.state)
            return await crawler.crawl(source)
        elif cat == "dataset":
            from radar.crawlers.hf_datasets import HFDatasetsCrawler
            crawler = HFDatasetsCrawler(self.store, self.state)
            return await crawler.crawl(source)
        return []

    def _score_items(self, items: list[ProcessedItem], priority: int) -> list[ProcessedItem]:
        """Score items and run quality + dedup."""
        existing = self._load_existing_items(days=3)
        kept, discarded = self.quality_filter.filter_batch(items, existing)

        for item in kept:
            item.score = compute_score(item, priority)

        self.filter_pipeline.assign_tiers(kept)
        return kept

    def _save_processed(self, filtered: dict) -> None:
        """Save processed items to JSON by type."""
        today = date.today().isoformat()
        all_items = (
            filtered["tier1"] + filtered["tier2"] +
            filtered["tier3"] + filtered["tier4"]
        )
        by_type: dict[str, list[dict]] = {}
        for item in all_items:
            by_type.setdefault(item.type, []).append(item.to_dict())

        for item_type, items in by_type.items():
            self.store.write_processed(today, item_type, items)

    def _load_existing_items(self, days: int = 7) -> list[ProcessedItem]:
        """Load existing ProcessedItems from recent processed data."""
        all_data = self.store.read_all_processed(days=days)
        items = []
        for item_type, item_list in all_data.items():
            for d in item_list:
                try:
                    items.append(ProcessedItem.from_dict(d))
                except Exception:
                    pass
        return items

    @staticmethod
    def _guess_category(source) -> str:
        """Guess category from source config if not explicitly set."""
        if source.category:
            return source.category
        if source.type == "feed" and source.channel:
            if source.channel.platform == "rss":
                if "arxiv" in source.channel.url.lower():
                    return "paper"
                return "blog"
            if source.channel.platform == "x":
                return "social"
            if source.channel.platform == "huggingface":
                if "model" in source.channel.url.lower():
                    return "model"
                if "dataset" in source.channel.url.lower():
                    return "dataset"
                return "model"
        for ch in source.channels:
            if ch.platform == "x":
                return "social"
            if ch.platform == "rss":
                return "blog"
        return "blog"

    # ── Search ──────────────────────────────────────────────

    async def search(
        self,
        query: str,
        item_type: str | None = None,
        days: int = 7,
        tier: str | None = None,
    ) -> str:
        """Search processed items by keyword."""
        all_data = self.store.read_all_processed(days=days)
        results = []

        tier_vals = None
        if tier:
            tier_vals = {int(t.strip()) for t in tier.split(",")}

        for typ, items in all_data.items():
            if item_type and typ != item_type:
                continue
            for item in items:
                # Tier filter
                if tier_vals is not None and item.get("tier", 3) not in tier_vals:
                    continue
                # Keyword match
                text = json.dumps(item, ensure_ascii=False).lower()
                if query.lower() in text:
                    results.append(item)

        results.sort(key=lambda x: x.get("score", 0), reverse=True)
        return self._format_search_results(query, results)

    def _format_search_results(self, query: str, results: list[dict]) -> str:
        """Format search results as markdown."""
        lines = [f'## Search Results: "{query}" ({len(results)} items)', ""]

        by_type: dict[str, list[dict]] = {}
        for r in results:
            by_type.setdefault(r.get("type", "unknown"), []).append(r)

        for typ, items in sorted(by_type.items()):
            lines.append(f"### {typ.title()}s ({len(items)})")
            for item in items[:10]:
                title = item.get("title", "Untitled")
                score = item.get("score", 0)
                ext = item.get("extracted", {})
                summary = ext.get("summary", "")[:150]
                item_id = item.get("id", "")
                lines.append(
                    f"- [{typ}] **{title}** ({score:.1f})\n"
                    f"  {summary} → `{item_id}`"
                )
            lines.append("")

        return "\n".join(lines)

    # ── Item detail ─────────────────────────────────────────

    async def get_item(self, item_id: str) -> str:
        """Get full detail for a specific item."""
        all_data = self.store.read_all_processed(days=90)
        for items in all_data.values():
            for item in items:
                if item.get("id") == item_id:
                    return self._format_item_detail(item)
        return f"Item `{item_id}` not found."

    def _format_item_detail(self, item: dict) -> str:
        """Format a single item as detailed markdown."""
        report = item.get("report_md", "")
        if report:
            return f"## {item.get('title', 'Untitled')}\n**Type**: {item.get('type')} | **Score**: {item.get('score')} | **Date**: {item.get('date')}\n**Source**: {item.get('source_name')}\n**Link**: {item.get('url')}\n\n---\n\n{report}"

        ext = item.get("extracted", {})
        lines = [
            f"## {item.get('title', 'Untitled')}",
            f"**Type**: {item.get('type')} | **Score**: {item.get('score')} | **Date**: {item.get('date')}",
            f"**Source**: {item.get('source_name')}",
            f"**Link**: {item.get('url')}",
            "",
            "### Summary",
            ext.get("summary", "No summary."),
        ]

        contributions = ext.get("contributions", [])
        if contributions:
            lines.append("\n### Contributions")
            for c in contributions:
                lines.append(f"- {c}")

        tags = ext.get("tags", [])
        if tags:
            lines.append(f"\n**Tags**: {', '.join(tags)}")

        topics = ext.get("topics", [])
        if topics:
            lines.append(f"\n**Topic**: {', '.join(topics)}")

        return "\n".join(lines)

    # ── Topics ──────────────────────────────────────────────

    def list_topics(self) -> str:
        """Format topic index as markdown."""
        topics = self.topic_manager.list_topics()
        if not topics:
            return "## Topic Index\n\nNo topics yet."

        lines = ["## Topic Index", ""]
        for t in topics:
            indent = ""
            key = t["key"]
            if "/" in key:
                depth = key.count("/")
                indent = "  " * depth
                display = key.split("/")[-1]
            else:
                display = key
            lines.append(
                f"{indent}- {display} ({t['entries']} items)"
            )
        return "\n".join(lines)
