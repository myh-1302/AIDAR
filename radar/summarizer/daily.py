"""Daily digest generation: Tier 1+2 items → formatted markdown."""

from datetime import date
from typing import Any

from radar.types import ProcessedItem, TierLevel
from radar.storage.file_store import FileStore


def generate_daily_digest(
    items: list[ProcessedItem],
    d: str | date | None = None,
    store: FileStore | None = None,
) -> str:
    """Generate a daily digest markdown from scored items.

    Args:
        items: List of scored ProcessedItems
        d: Date string (YYYY-MM-DD) or date object
        store: Optional FileStore to persist the digest

    Returns:
        Markdown-formatted daily digest
    """
    d_str = d if isinstance(d, str) else (d.isoformat() if d else date.today().isoformat())

    tier1 = [i for i in items if i.tier == TierLevel.TIER_1]
    tier2 = [i for i in items if i.tier == TierLevel.TIER_2]

    lines = [
        f"# AI Radar Daily Digest — {d_str}",
        "",
    ]

    if tier1:
        lines.append(f"## Today's Headlines ({len(tier1)})")
        lines.append("")
        for item in sorted(tier1, key=lambda x: x.score, reverse=True):
            type_icon = _type_icon(item.type)
            lines.append(
                f"- {type_icon} [{item.type}] **{item.title}** — "
                f"{item.extracted.summary[:150]} ({item.score})"
            )

    if tier2:
        lines.append("")
        lines.append(f"## Worth Noting ({len(tier2)})")
        lines.append("")
        for item in sorted(tier2, key=lambda x: x.score, reverse=True):
            type_icon = _type_icon(item.type)
            lines.append(
                f"- {type_icon} [{item.type}] **{item.title}** — "
                f"{item.extracted.summary[:120]} ({item.score})"
            )

    if not tier1 and not tier2:
        lines.append("")
        lines.append("_No significant items today._")

    lines.append("")
    lines.append(f"---")
    lines.append(f"_Generated {d_str}_")

    digest = "\n".join(lines)

    if store:
        store.write_daily_digest(d_str, digest)

    return digest


def _type_icon(item_type: str) -> str:
    icons = {
        "paper": "📄",
        "blog": "📝",
        "news": "📰",
        "social": "💬",
        "model": "🤖",
        "dataset": "📊",
        "project": "💻",
    }
    return icons.get(item_type, "•")
