"""Summarizer package: daily digest, topic accumulation, cross-reference linking."""

from radar.summarizer.daily import generate_daily_digest
from radar.summarizer.topics import TopicManager
from radar.summarizer.linker import CrossLinker

__all__ = ["generate_daily_digest", "TopicManager", "CrossLinker"]
