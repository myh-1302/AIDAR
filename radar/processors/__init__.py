"""Processors package: LLM client, prompts, quality filter, entity discovery."""

from radar.processors.llm_client import LLMClient
from radar.processors.quality_filter import QualityFilter

__all__ = ["LLMClient", "QualityFilter"]
