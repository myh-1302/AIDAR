"""Base crawler interface and shared utilities."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod

from radar.types import ProcessedItem, SourceConfig
from radar.storage.file_store import FileStore
from radar.storage.state_manager import StateManager


class BaseCrawler(ABC):
    """Abstract base for all content-type crawlers."""

    def __init__(self, store: FileStore, state: StateManager):
        self.store = store
        self.state = state

    @property
    @abstractmethod
    def content_type(self) -> str:
        """Return the content type string: 'blog', 'news', 'social', 'paper'."""
        ...

    @abstractmethod
    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        """Crawl a single source, returning processed items."""
        ...

    async def crawl_many(self, sources: list[SourceConfig]) -> list[ProcessedItem]:
        """Crawl multiple sources sequentially."""
        results = []
        for source in sources:
            items = await self.crawl(source)
            results.extend(items)
        return results

    def mode(self) -> str:
        """Return 'A' for direct-extract or 'B' for download-then-extract."""
        return "A"

    # ── Markdown cleaning ─────────────────────────────────────

    @staticmethod
    def clean_markdown(md: str) -> str:
        """Strip navigation chrome, menus, TOC, footers from crawled markdown."""
        if not md:
            return md

        lines = md.split("\n")
        cleaned: list[str] = []
        in_noise = True  # start in noise zone (header nav)
        seen_headings: set[str] = set()

        for line in lines:
            stripped = line.strip()

            # Always skip: skip-to-content, login CTAs, cookie banners, social share
            if BaseCrawler._is_chrome_line(stripped):
                continue

            # Detect article start: a level-1 or level-2 heading (not nav item)
            is_main_heading = bool(re.match(r'^#\s+.+', stripped))
            is_section_heading = bool(re.match(r'^##\s+.+', stripped))

            if is_main_heading or (is_section_heading and len(stripped) > 10):
                in_noise = False

            # Skip TOC lines (short bullet links that match headings we'll see later)
            if re.match(r'^\s*[-*]\s+\[.+\]\(.+\)\s*$', stripped) and len(stripped) < 100:
                # Could be TOC or nav — skip if short
                continue

            # Skip nav-like bullet lists before content
            if in_noise and re.match(r'^\s*[-*]\s+.{1,60}$', stripped):
                continue

            # Skip "opens in a new window" notes
            stripped = re.sub(r'\(opens in a new window\)', '', stripped).strip()
            stripped = re.sub(r'opens in a new window', '', stripped).strip()

            if not stripped and in_noise:
                continue

            if not in_noise or is_main_heading or is_section_heading:
                cleaned.append(line)

        result = "\n".join(cleaned)

        # Remove trailing clutter after the last meaningful line
        result = BaseCrawler._trim_tail(result)

        # Remove excessive blank lines
        result = re.sub(r'\n{4,}', '\n\n\n', result)

        return result.strip()

    @staticmethod
    def _is_chrome_line(line: str) -> bool:
        """Return True if the line is definitely nav/site chrome."""
        noise_patterns = [
            r'^\[Skip to (main )?content\]',
            r'^Skip to main content$',
            r'^(Log ?[Ii]n|Sign ?[Ii]n|Sign ?[Uu]p)\b',
            r'^Try (ChatGPT|Codex|Claude|Gemini)',
            r'^\[?(Try|Download|Get) (ChatGPT|Codex|Claude|Gemini)',
            r'^Cookies?\b',
            r'^Accept (All )?Cookies',
            r'^Privacy (Policy|Notice|Settings)',
            r'^Cookie (Policy|Settings|Preferences)',
            r'^Share (this|on|to) ',
            r'^Follow (us|on) ',
            r'^(Loading|Please wait|Redirecting)',
            r'^\[.*social.*icon\]',
            r'^Table of contents$',
            r'^\d+\.\s+\[.+\]\(.+\)\s*$',  # numbered TOC entries
        ]
        for pat in noise_patterns:
            if re.search(pat, line):
                return True
        return False

    @staticmethod
    def _trim_tail(md: str) -> str:
        """Remove footer boilerplate from the end of the markdown."""
        footer_markers = [
            r'\n---\s*\n',
            r'\n\*\*\*+\s*\n',
            r'\n#{1,3}\s+(Related|More|You (may|might)|See also|About the author)',
            r'\n#{1,3}\s+(Footer|Contact|Company|Legal|Resources|Products)',
        ]
        for pat in footer_markers:
            m = re.search(pat, md)
            if m and m.start() > len(md) * 0.4:  # only trim if in second half
                md = md[: m.start()]
                break
        return md
