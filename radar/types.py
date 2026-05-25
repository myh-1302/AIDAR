"""Core dataclasses for the AI Radar system."""

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any


class TierLevel(IntEnum):
    TIER_1 = 1  # Headlines: score >= 6.0
    TIER_2 = 2  # Summary: score >= 3.0
    TIER_3 = 3  # Archive: score >= 1.0
    TIER_4 = 4  # Discard: score < 1.0


@dataclass
class SourceChannel:
    platform: str  # "x", "github", "rss"
    id: str = ""  # username / org id
    url: str = ""  # RSS url


@dataclass
class SourceConfig:
    type: str  # "person", "org", "feed"
    name: str
    channels: list[SourceChannel] = field(default_factory=list)
    channel: SourceChannel | None = None  # single channel (feed type)
    website: str = ""
    category: str = ""  # "blog", "news", "paper", "social"
    tags: list[str] = field(default_factory=list)
    priority: int = 5  # 1=highest, 9=lowest


@dataclass
class CrawlState:
    seen_ids: set[str] = field(default_factory=set)
    seen_urls: set[str] = field(default_factory=set)
    content_hashes: dict[str, str] = field(default_factory=dict)
    last_crawl_times: dict[str, float] = field(default_factory=dict)


@dataclass
class ExtractedFields:
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)  # dynamic topic paths e.g. ["llm/agent"]
    mentioned_projects: list[str] = field(default_factory=list)
    mentioned_models: list[str] = field(default_factory=list)
    mentioned_people: list[str] = field(default_factory=list)
    mentioned_orgs: list[str] = field(default_factory=list)
    # Paper-specific
    contributions: list[str] = field(default_factory=list)
    methods: list[dict] = field(default_factory=list)
    experiments: list[dict] = field(default_factory=list)
    datasets: list[dict] = field(default_factory=list)


@dataclass
class ProcessedItem:
    id: str
    type: str  # "paper", "blog", "news", "social", "model", "dataset", "project"
    title: str = ""
    url: str = ""
    source_name: str = ""
    date: str = ""  # YYYY-MM-DD
    score: float = 0.0
    tier: TierLevel = TierLevel.TIER_3
    extracted: ExtractedFields = field(default_factory=ExtractedFields)
    raw: dict[str, Any] = field(default_factory=dict)
    cross_refs: list[str] = field(default_factory=list)
    report_md: str = ""
    raw_md_path: str = ""
    also_covered_by: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "url": self.url,
            "source_name": self.source_name,
            "date": self.date,
            "score": self.score,
            "tier": int(self.tier),
            "report_md": self.report_md,
            "raw": self.raw,
            "extracted": {
                "summary": self.extracted.summary,
                "tags": self.extracted.tags,
                "topics": self.extracted.topics,
                "mentioned_projects": self.extracted.mentioned_projects,
                "mentioned_models": self.extracted.mentioned_models,
                "mentioned_people": self.extracted.mentioned_people,
                "mentioned_orgs": self.extracted.mentioned_orgs,
                "contributions": self.extracted.contributions,
                "methods": self.extracted.methods,
                "experiments": self.extracted.experiments,
                "datasets": self.extracted.datasets,
            },
            "cross_refs": self.cross_refs,
            "also_covered_by": self.also_covered_by,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ProcessedItem":
        ext = d.get("extracted", {})
        return cls(
            id=d.get("id", ""),
            type=d.get("type", ""),
            title=d.get("title", ""),
            url=d.get("url", ""),
            source_name=d.get("source_name", ""),
            date=d.get("date", ""),
            score=d.get("score", 0.0),
            tier=TierLevel(d.get("tier", 3)),
            extracted=ExtractedFields(
                summary=ext.get("summary", ""),
                tags=ext.get("tags", []),
                topics=ext.get("topics", []),
                mentioned_projects=ext.get("mentioned_projects", []),
                mentioned_models=ext.get("mentioned_models", []),
                mentioned_people=ext.get("mentioned_people", []),
                mentioned_orgs=ext.get("mentioned_orgs", []),
                contributions=ext.get("contributions", []),
                methods=ext.get("methods", []),
                experiments=ext.get("experiments", []),
                datasets=ext.get("datasets", []),
            ),
            raw=d.get("raw", {}),
            cross_refs=d.get("cross_refs", []),
            also_covered_by=d.get("also_covered_by", []),
        )


@dataclass
class ScoringFactors:
    priority_factor: float = 1.0
    freshness: float = 1.0
    engagement: float = 1.0
    type_weight: float = 1.0
