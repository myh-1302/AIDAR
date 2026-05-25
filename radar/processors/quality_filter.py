"""Quality filter (Tier 1) and dedup (Tier 2) for processed items."""

from __future__ import annotations

from radar.types import ProcessedItem
from radar.storage.state_manager import StateManager


class QualityFilter:
    """Layer-1 quality filtering and Layer-2 dedup."""

    # Summary must be at least this long to pass
    MIN_SUMMARY_LEN = 10

    # Keywords indicating LLM refusal
    REFUSAL_KEYWORDS = ["I cannot", "无法", "抱歉", "I'm sorry", "As an AI"]

    # Title similarity threshold for merge
    SIMILARITY_THRESHOLD = 0.85

    def __init__(self, state: StateManager):
        self.state = state

    def quality_check(self, item: ProcessedItem) -> bool:
        """Layer 1: Quality filter. Returns True if item passes."""
        s = item.extracted.summary

        # Empty or too-short summary → discard
        if not s or len(s.strip()) < self.MIN_SUMMARY_LEN:
            return False

        # LLM refusal detection
        for kw in self.REFUSAL_KEYWORDS:
            if kw in s:
                return False

        # Tags check — papers can pass without tags (abstract still useful)
        if item.type in ("blog", "news", "social") and not item.extracted.tags:
            return False

        # Social: empty text → discard
        if item.type == "social" and not item.extracted.summary:
            return False

        return True

    def dedup_check(self, item: ProcessedItem, existing_items: list[ProcessedItem]) -> str:
        """Layer 2: Dedup check. Returns 'discard', 'merge', or 'keep'."""
        # URL exact match
        if item.url and item.url in self.state._seen_urls:
            return "discard"

        # ID exact match
        if item.id and item.id in self.state._seen_ids:
            return "discard"

        # Title similarity check (blog/news/paper only)
        if item.type in ("blog", "news", "paper"):
            for existing in existing_items:
                if existing.type != item.type:
                    continue
                sim = StateManager.title_similarity(item.title, existing.title)
                if sim > self.SIMILARITY_THRESHOLD:
                    return "merge"

        return "keep"

    def filter_batch(
        self,
        items: list[ProcessedItem],
        existing_items: list[ProcessedItem],
    ) -> tuple[list[ProcessedItem], list[ProcessedItem]]:
        """Run quality + dedup over a batch. Returns (kept, discarded)."""
        kept: list[ProcessedItem] = []
        discarded: list[ProcessedItem] = []

        for item in items:
            if not self.quality_check(item):
                discarded.append(item)
                continue

            dedup = self.dedup_check(item, existing_items)
            if dedup == "discard":
                discarded.append(item)
            elif dedup == "merge":
                # Merge: record cross-ref but keep existing
                item.also_covered_by.append(item.url)
                discarded.append(item)
            else:
                kept.append(item)

        return kept, discarded
