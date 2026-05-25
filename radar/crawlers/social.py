"""Social crawler: Crawl4AI + JsonCssExtractionStrategy (Mode A, zero LLM cost)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from crawl4ai import (
    AsyncWebCrawler,
    BrowserConfig,
    CrawlerRunConfig,
    JsonCssExtractionStrategy,
    CacheMode,
)

from radar.crawlers.base import BaseCrawler
from radar.types import ProcessedItem, ExtractedFields, SourceConfig
from radar.storage.state_manager import StateManager


SOCIAL_SCHEMA = {
    "name": "Tweets",
    "baseSelector": "article[data-testid='tweet']",
    "fields": [
        {"name": "text", "selector": "[data-testid='tweetText']", "type": "text"},
        {"name": "author", "selector": "[data-testid='User-Name'] a", "type": "text"},
        {"name": "username", "selector": "[data-testid='User-Name'] span", "type": "text"},
        {"name": "date", "selector": "time", "type": "attribute", "attribute": "datetime"},
        {"name": "likes", "selector": "[data-testid='like'] span", "type": "text"},
        {"name": "reposts", "selector": "[data-testid='retweet'] span", "type": "text"},
        {"name": "replies", "selector": "[data-testid='reply'] span", "type": "text"},
        {"name": "views", "selector": "[role='link'] span", "type": "text"},
    ],
}


class SocialCrawler(BaseCrawler):
    """Crawl social media (X/Twitter) with CSS extraction — zero LLM cost."""

    content_type = "social"

    def __init__(self, store, state, cookies_path: str = "x_cookies.json"):
        super().__init__(store, state)
        self.cookies_path = cookies_path

    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        items: list[ProcessedItem] = []

        # Get username from source channels
        username = self._get_username(source)
        if not username:
            return items

        # Load cookies
        cookies = self._load_cookies()

        browser_config = BrowserConfig(
            headless=True,
            viewport_width=1920,
            viewport_height=1080,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            cookies=cookies if cookies else None,
        )

        extraction = JsonCssExtractionStrategy(schema=SOCIAL_SCHEMA)

        config = CrawlerRunConfig(
            extraction_strategy=extraction,
            wait_for="article[data-testid='tweet']",
            scan_full_page=True,
            scroll_delay=2.5,
            remove_overlay_elements=True,
            page_timeout=60000,
            cache_mode=CacheMode.BYPASS,
        )

        try:
            async with AsyncWebCrawler(config=browser_config) as crawler:
                result = await crawler.arun(
                    url=f"https://x.com/{username}",
                    config=config,
                )
        except Exception:
            return items

        if not result.success:
            return items

        today = date.today().isoformat()
        source_slug = source.name.lower().replace(" ", "_")

        # Save raw markdown
        clean_md = self.clean_markdown(result.markdown or "")
        self.store.write_raw_md(source_slug, today, clean_md)

        # Parse extracted content (CSS extraction returns structured data)
        tweets = self._parse_extracted(result.extracted_content)
        if isinstance(tweets, dict):
            tweets = [tweets]

        for tweet in tweets:
            if not isinstance(tweet, dict):
                continue
            tweet_text = tweet.get("text", "")
            tweet_id = tweet.get("id", str(hash(tweet_text)))
            tweet_date = tweet.get("date", today)

            # Skip if already seen
            if not self.state.is_new(f"social:{tweet_id}"):
                continue

            metrics = {
                "likes": self._parse_metric(tweet.get("likes", "0")),
                "reposts": self._parse_metric(tweet.get("reposts", "0")),
                "replies": self._parse_metric(tweet.get("replies", "0")),
                "views": self._parse_metric(tweet.get("views", "0")),
            }

            self.state.mark_seen(f"social:{tweet_id}")

            item = ProcessedItem(
                id=f"social:{tweet_id}",
                type="social",
                title=tweet_text[:100],
                url=f"https://x.com/{username}/status/{tweet_id}",
                source_name=source.name,
                date=tweet_date,
                extracted=ExtractedFields(
                    summary=tweet_text[:200],
                    mentioned_people=[
                        tweet.get("author", {}).get("name", "")
                    ] if tweet.get("author") else [],
                ),
                raw={"metrics": metrics, "username": username, "tweet_id": tweet_id},
            )
            items.append(item)

        return items

    def _get_username(self, source: SourceConfig) -> str | None:
        """Get X.com username from source config."""
        if source.channel and source.channel.platform == "x":
            return source.channel.id
        for ch in source.channels:
            if ch.platform == "x" and ch.id:
                return ch.id
        return None

    def _load_cookies(self) -> list[dict] | None:
        """Load cookies from JSON file."""
        path = Path(self.cookies_path)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text())
            if isinstance(data, dict):
                raw = data.get("cookies", [])
            elif isinstance(data, list):
                raw = data
            else:
                return None

            same_site_map = {
                "no_restriction": "None", "unspecified": "Lax",
                "lax": "Lax", "strict": "Strict", "none": "None",
            }
            clean = []
            for c in raw:
                domain = (c.get("domain", "") or "").lstrip(".")
                name, value = c.get("name", ""), c.get("value", "")
                if not domain or not name:
                    continue
                clean.append({
                    "name": name, "value": value, "domain": domain,
                    "path": c.get("path", "/"),
                    "secure": c.get("secure", False),
                    "sameSite": same_site_map.get(c.get("sameSite", "Lax"), "Lax"),
                })
            return clean
        except (json.JSONDecodeError, OSError):
            return None

    @staticmethod
    def _parse_extracted(raw) -> list[dict]:
        """Parse extracted content from CSS extraction strategy."""
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict):
            return [raw]
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return parsed
                return [parsed] if isinstance(parsed, dict) else []
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    @staticmethod
    def _parse_metric(val: str) -> int:
        """Parse metric values like '19K' or '1.2M' to integers."""
        if not val:
            return 0
        if isinstance(val, (int, float)):
            return int(val)
        val = val.strip().upper().replace(",", "")
        try:
            if val.endswith("K"):
                return int(float(val[:-1]) * 1000)
            if val.endswith("M"):
                return int(float(val[:-1]) * 1_000_000)
            return int(float(val))
        except ValueError:
            return 0
