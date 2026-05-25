"""Load and validate sources.json configuration."""

import json
from pathlib import Path
from radar.types import SourceChannel, SourceConfig


def load_sources(path: str | Path = "sources.json") -> list[SourceConfig]:
    """Load and validate source configurations from JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    sources = []
    for item in raw:
        channels = []
        for ch in item.get("channels", []):
            channels.append(SourceChannel(
                platform=ch.get("platform", ""),
                id=ch.get("id", ""),
                url=ch.get("url", ""),
            ))
        single_channel = None
        if "channel" in item:
            sc = item["channel"]
            single_channel = SourceChannel(
                platform=sc.get("platform", ""),
                id=sc.get("id", ""),
                url=sc.get("url", ""),
            )
        sources.append(SourceConfig(
            type=item.get("type", "feed"),
            name=item.get("name", ""),
            channels=channels,
            channel=single_channel,
            website=item.get("website", ""),
            category=item.get("category", ""),
            tags=item.get("tags", []),
            priority=item.get("priority", 5),
        ))
    return sources


def source_to_slug(source: SourceConfig) -> str:
    """Generate a filesystem-safe slug from a source name."""
    return source.name.lower().replace(" ", "_").replace(".", "_").replace("/", "_")
