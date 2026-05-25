#!/usr/bin/env python3
"""AI Radar CLI — multi-source crawl, score, search, digest.

Usage:
    python -m radar scan                    # Full scan of all sources
    python -m radar scan --source arxiv    # Scan specific source
    python -m radar scan --force           # Force re-crawl (ignore intervals)
    python -m radar search "transformer"   # Keyword search
    python -m radar search "agent" --type paper --tier 1,2 --days 14
    python -m radar topics                 # List topic index
    python -m radar topics llm/agent       # Show specific topic
    python -m radar digest                 # Show today's digest
    python -m radar digest --date 2026-05-23
    python -m radar item paper:2501.12345  # Show item detail
    python -m radar reset                  # Reset crawl state
    python -m radar sources                # List configured sources
"""

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from radar.engine import RadarEngine


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AI Radar — multi-source AI news & paper tracker")
    sub = p.add_subparsers(dest="command", help="Available commands")

    # scan
    sp = sub.add_parser("scan", help="Run a full scan of all sources")
    sp.add_argument("--source", "-s", default=None, help="Filter by source name or category")
    sp.add_argument("--force", "-f", action="store_true", help="Force re-crawl (reset intervals)")

    # search
    sq = sub.add_parser("search", help="Search processed items by keyword")
    sq.add_argument("query", help="Search keyword")
    sq.add_argument("--type", "-t", dest="item_type", default=None, help="Content type filter")
    sq.add_argument("--tier", default=None, help="Tier filter (e.g. 1,2)")
    sq.add_argument("--days", "-d", type=int, default=7, help="Days to search back (default 7)")

    # topics
    st = sub.add_parser("topics", help="List topic index or show a topic")
    st.add_argument("topic_key", nargs="?", default=None, help="Optional topic key to view")

    # digest
    sd = sub.add_parser("digest", help="Show daily digest")
    sd.add_argument("--date", "-d", default=None, help="Date (YYYY-MM-DD), default today")

    # item
    si = sub.add_parser("item", help="Show full detail for a specific item")
    si.add_argument("item_id", help="Item ID (e.g. paper:2501.12345)")

    # reset
    sr = sub.add_parser("reset", help="Reset crawl state (re-crawl all on next scan)")
    sr.add_argument("--source", "-s", default=None, help="Reset only a specific source")

    # sources
    ss = sub.add_parser("sources", help="List configured sources")

    return p


def _load_engine(sources_path: str = "sources.json", data_dir: str = "data/radar") -> RadarEngine:
    return RadarEngine(sources_path=sources_path, data_dir=data_dir)


async def cmd_scan(engine: RadarEngine, args: argparse.Namespace) -> None:
    if args.force:
        sources = engine._load_sources()
        from radar.source_config import source_to_slug
        for s in sources:
            slug = source_to_slug(s)
            engine.state.reset_source(slug)
        print(f"🔄 Reset crawl intervals for {len(sources)} sources.\n")

    result = await engine.scan(source_filter=args.source)
    stats = result.get("stats", {})
    print(f"\n📊 Sources checked: {stats.get('checked', 0)}")
    print(f"🆕 New items:       {stats.get('new', 0)}")
    print(f"⏭️  Skipped:          {stats.get('skipped', 0)}")
    print(f"⭐ T1 (headlines):  {result.get('tier1_count', 0)}")
    print(f"🔹 T2 (notable):    {result.get('tier2_count', 0)}")
    print(f"📁 T3 (archive):    {result.get('tier3_count', 0)}")
    print(f"🗑️  T4 (discard):    {result.get('tier4_count', 0)}")

    digest = result.get("digest", "")
    if digest:
        print(f"\n{'=' * 60}")
        print(digest)


async def cmd_search(engine: RadarEngine, args: argparse.Namespace) -> None:
    result = await engine.search(
        query=args.query,
        item_type=args.item_type,
        days=args.days,
        tier=args.tier,
    )
    print(result)


async def cmd_topics(engine: RadarEngine, args: argparse.Namespace) -> None:
    if args.topic_key:
        content = engine.topic_manager.get_topic(args.topic_key)
        if content:
            print(content)
        else:
            print(f"Topic '{args.topic_key}' not found.")
            print()
            print(engine.list_topics())
    else:
        print(engine.list_topics())


def cmd_digest(engine: RadarEngine, args: argparse.Namespace) -> None:
    d = args.date or date.today().isoformat()
    content = engine.store.read_daily_digest(d)
    if content:
        print(content)
    else:
        print(f"No digest found for {d}.\nRun 'python -m radar scan' to generate one.")


async def cmd_item(engine: RadarEngine, args: argparse.Namespace) -> None:
    result = await engine.get_item(args.item_id)
    print(result)


def cmd_reset(engine: RadarEngine, args: argparse.Namespace) -> None:
    if args.source:
        from radar.source_config import source_to_slug
        sources = engine._load_sources()
        for s in sources:
            slug = source_to_slug(s)
            if args.source.lower() in s.name.lower() or args.source.lower() in slug:
                engine.state.reset_source(slug)
                print(f"✅ Reset crawl state for: {s.name}")
                return
        print(f"❌ Source '{args.source}' not found.")
    else:
        engine.state.reset_all()
        print("✅ Reset all crawl state. Next scan will re-crawl everything.")


def cmd_sources(engine: RadarEngine) -> None:
    sources = engine._load_sources()
    cat_icons = {
        "blog": "📝", "news": "📰", "paper": "📄",
        "social": "💬", "model": "🤖", "dataset": "📊",
    }
    print(f"Configured Sources ({len(sources)}):\n")
    for s in sources:
        icon = cat_icons.get(s.category, "•")
        channels = s.channels if s.channels else ([s.channel] if s.channel else [])
        ch_str = ", ".join(ch.platform for ch in channels if ch)
        print(f"  {icon} [{s.category or '?'}] {s.name} (P{s.priority}) — {ch_str}")


async def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    engine = _load_engine()

    match args.command:
        case "scan":
            await cmd_scan(engine, args)
        case "search":
            await cmd_search(engine, args)
        case "topics":
            await cmd_topics(engine, args)
        case "digest":
            cmd_digest(engine, args)
        case "item":
            await cmd_item(engine, args)
        case "reset":
            cmd_reset(engine, args)
        case "sources":
            cmd_sources(engine)
        case _:
            parser.print_help()


if __name__ == "__main__":
    asyncio.run(main())
