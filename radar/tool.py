"""RadarSearchTool — integrates with aidar's Tool system for agent-driven search."""

from __future__ import annotations

from typing import Any

from aidar.agent.tools.base import Tool, tool_parameters

_RADAR_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": ["search", "item", "fetch", "scan", "topics"],
            "description": (
                "search: keyword search across all content; "
                "item: view full detail of one item by ID; "
                "fetch: force-crawl a specific source; "
                "scan: full scan of all sources; "
                "topics: list topic index"
            ),
        },
        "query": {
            "type": "string",
            "description": "For 'search': keyword query. For 'item': item ID (e.g. 'paper:2501.12345v1'). For 'fetch': source name or identifier. For 'scan': optional source filter.",
        },
        "type": {
            "type": "string",
            "description": "Filter by content type: paper, blog, news, social, model, dataset, project",
        },
        "days": {
            "type": "integer",
            "description": "Number of days to search back (default 7)",
            "minimum": 1,
            "maximum": 90,
        },
        "tier": {
            "type": "string",
            "description": "Comma-separated tier levels: 1,2,3 (default all)",
        },
    },
    "required": ["action"],
}


@tool_parameters(_RADAR_SCHEMA)
class RadarSearchTool(Tool):
    """Agent tool for searching and navigating the AI Radar system.

    Five actions:
    - search "transformer attention" --type paper --days 7 --tier 1,2
    - item paper:2501.12345v1
    - fetch social:markchen90
    - scan (or scan --query arxiv_cs_ai)
    - topics (or topics llm)
    """

    _ENGINE = None

    @classmethod
    def set_engine(cls, engine) -> None:
        cls._ENGINE = engine

    @classmethod
    def get_engine(cls):
        if cls._ENGINE is None:
            from radar.engine import RadarEngine
            cls._ENGINE = RadarEngine()
        return cls._ENGINE

    @property
    def name(self) -> str:
        return "radar_search"

    @property
    def description(self) -> str:
        return (
            "Search and navigate the AI Radar knowledge base. "
            "Actions: search (keyword search), item (view detail), "
            "fetch (force-crawl a source), scan (full scan), topics (list topics)."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, action: str, query: str = "", type: str = "", days: int = 7, tier: str = "", **kwargs) -> str:
        engine = self.get_engine()

        if action == "search":
            if not query:
                return "Error: 'query' is required for search action."
            return await engine.search(
                query=query, item_type=type or None, days=days, tier=tier or None,
            )

        elif action == "item":
            if not query:
                return "Error: 'query' (item ID) is required for item action."
            return await engine.get_item(query)

        elif action == "fetch":
            if not query:
                return "Error: 'query' (source identifier) is required for fetch action."
            result = await engine.scan(source_filter=query)
            return self._format_scan_result(result)

        elif action == "scan":
            result = await engine.scan(source_filter=query or None)
            return self._format_scan_result(result)

        elif action == "topics":
            if query:
                topic_content = engine.topic_manager.get_topic(query)
                if topic_content:
                    return topic_content
                return f"Topic '{query}' not found.\n\n{engine.list_topics()}"
            return engine.list_topics()

        else:
            return f"Unknown action: {action}. Use: search, item, fetch, scan, topics."

    @staticmethod
    def _format_scan_result(result: dict) -> str:
        """Format a scan result as markdown."""
        stats = result.get("stats", {})
        lines = [
            f"## Scan Complete ({result.get('stats', {}).get('checked', 0)} sources checked)",
            "",
            f"| Metric | Count |",
            f"|--------|-------|",
            f"| Sources checked | {stats.get('checked', 0)} |",
            f"| New items | {stats.get('new', 0)} |",
            f"| Skipped (interval) | {stats.get('skipped', 0)} |",
            f"| TIER 1 (headlines) | {result.get('tier1_count', 0)} |",
            f"| TIER 2 (notable) | {result.get('tier2_count', 0)} |",
            f"| TIER 3 (archive) | {result.get('tier3_count', 0)} |",
            f"| TIER 4 (discard) | {result.get('tier4_count', 0)} |",
        ]
        digest = result.get("digest", "")
        if digest:
            lines.append("")
            lines.append(digest)
        return "\n".join(lines)


# ── Cron registration helper ────────────────────────────────

def register_radar_cron(cron_service, engine=None) -> None:
    """Register radar cron jobs with the aidar CronService.

    Call this during app startup to schedule radar-crawl and radar-digest.
    Usage:
        from radar.tool import register_radar_cron
        register_radar_cron(cron_service)
    """
    from aidar.cron.types import CronJob, CronSchedule, CronPayload

    if engine is None:
        from radar.engine import RadarEngine
        engine = RadarEngine()

    RadarSearchTool.set_engine(engine)

    # radar-crawl: every 4 hours
    cron_service.register_system_job(CronJob(
        id="radar-crawl",
        name="radar-crawl",
        schedule=CronSchedule(kind="every", every_ms=4 * 3600 * 1000),
        payload=CronPayload(
            kind="agent_turn",
            message="/radar_search scan",
            deliver=False,
        ),
    ))

    # radar-digest: daily at 23:00
    cron_service.register_system_job(CronJob(
        id="radar-digest",
        name="radar-digest",
        schedule=CronSchedule(kind="cron", expr="0 23 * * *"),
        payload=CronPayload(
            kind="agent_turn",
            message="Generate daily AI radar digest",
            deliver=False,
        ),
    ))
