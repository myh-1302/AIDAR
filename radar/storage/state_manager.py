"""Crawl state management: dedup, content hashing, last-crawl tracking."""

import hashlib
import time
from datetime import date
from typing import Any

from radar.storage.file_store import FileStore


class StateManager:
    """Tracks seen items, URLs, content hashes, and last-crawl times.

    Dedup logic:
      - URL match → DISCARD
      - arxiv_id / guid match → DISCARD
      - content hash match → DISCARD (same content, different URL)
    """

    def __init__(self, store: FileStore):
        self.store = store
        self._seen_ids: set[str] = set()
        self._seen_urls: set[str] = set()
        self._content_hashes: dict[str, str] = {}
        self._last_crawl: dict[str, float] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        data = self.store.read_state("crawl_state")
        self._seen_ids = set(data.get("seen_ids", []))
        self._seen_urls = set(data.get("seen_urls", []))
        self._content_hashes = data.get("content_hashes", {})
        self._last_crawl = data.get("last_crawl_times", {})
        # cleanup: only keep last 100K entries per set
        if len(self._seen_ids) > 100_000:
            self._seen_ids = set(list(self._seen_ids)[-50_000:])
        if len(self._seen_urls) > 100_000:
            self._seen_urls = set(list(self._seen_urls)[-50_000:])
        self._loaded = True

    def _persist(self) -> None:
        self.store.write_state("crawl_state", {
            "seen_ids": list(self._seen_ids),
            "seen_urls": list(self._seen_urls),
            "content_hashes": self._content_hashes,
            "last_crawl_times": self._last_crawl,
        })

    def is_new(self, item_id: str, url: str = "", content_hash: str = "") -> bool:
        """Check if an item is new (not previously seen)."""
        self._ensure_loaded()
        if item_id and item_id in self._seen_ids:
            return False
        if url and url in self._seen_urls:
            return False
        if content_hash and content_hash in self._content_hashes:
            return False
        return True

    def mark_seen(self, item_id: str, url: str = "", content_hash: str = "") -> None:
        """Record an item as seen."""
        self._ensure_loaded()
        if item_id:
            self._seen_ids.add(item_id)
        if url:
            self._seen_urls.add(url)
        if content_hash:
            self._content_hashes[content_hash] = item_id
        self._persist()

    def should_crawl(self, source_key: str, min_interval_hours: float) -> bool:
        """Check if enough time has passed since last crawl for a source."""
        self._ensure_loaded()
        last = self._last_crawl.get(source_key, 0)
        return (time.time() - last) >= (min_interval_hours * 3600)

    def record_crawl(self, source_key: str) -> None:
        """Record that a crawl just happened for a source."""
        self._ensure_loaded()
        self._last_crawl[source_key] = time.time()
        self._persist()

    def reset_source(self, source_key: str) -> None:
        """Reset crawl interval for a specific source."""
        self._ensure_loaded()
        self._last_crawl.pop(source_key, None)
        self._persist()

    def reset_all(self) -> None:
        """Reset all crawl state."""
        self._ensure_loaded()
        self._last_crawl.clear()
        self._seen_ids.clear()
        self._seen_urls.clear()
        self._content_hashes.clear()
        self._persist()

    @staticmethod
    def content_hash(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    @staticmethod
    def title_similarity(title1: str, title2: str) -> float:
        """Simple word-overlap similarity for title dedup."""
        words1 = set(title1.lower().split())
        words2 = set(title2.lower().split())
        if not words1 or not words2:
            return 0.0
        intersection = words1 & words2
        return len(intersection) / min(len(words1), len(words2))
