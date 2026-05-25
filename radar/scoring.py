"""Importance scoring: priority × freshness × engagement × type_weight."""

from datetime import date, datetime

from radar.types import ProcessedItem, ScoringFactors


TYPE_WEIGHTS = {
    "paper": 1.5,
    "model": 1.4,
    "project": 1.2,
    "dataset": 1.1,
    "blog": 1.0,
    "news": 0.8,
    "social": 0.5,
}


def compute_score(item: ProcessedItem, source_priority: int) -> float:
    """Compute importance score for a processed item."""
    priority_factor = 1.0 / source_priority
    freshness = _compute_freshness(item.date)
    engagement = _compute_engagement(item)
    type_weight = TYPE_WEIGHTS.get(item.type, 1.0)

    return round(priority_factor * freshness * engagement * type_weight, 2)


def compute_factors(item: ProcessedItem, source_priority: int) -> ScoringFactors:
    """Return individual scoring factors for debugging/display."""
    return ScoringFactors(
        priority_factor=1.0 / source_priority,
        freshness=_compute_freshness(item.date),
        engagement=_compute_engagement(item),
        type_weight=TYPE_WEIGHTS.get(item.type, 1.0),
    )


def _compute_freshness(item_date: str) -> float:
    """Compute freshness: max(0.1, 1.0 - days_since/30)."""
    if not item_date:
        return 0.1
    try:
        d = datetime.strptime(item_date[:10], "%Y-%m-%d").date()
        days = (date.today() - d).days
    except (ValueError, TypeError):
        return 0.1
    return max(0.1, 1.0 - days / 30.0)


def _compute_engagement(item: ProcessedItem) -> float:
    """Compute engagement factor based on item type."""
    if item.type == "social":
        metrics = item.raw.get("metrics", {})
        likes = metrics.get("likes", 0)
        reposts = metrics.get("reposts", 0)
        replies = metrics.get("replies", 0)
        return min((likes + reposts * 2 + replies * 1.5) / 500.0, 3.0)

    if item.type == "paper":
        contribs = len(item.extracted.contributions)
        methods = len(item.extracted.methods)
        tags = len(item.extracted.tags)
        abstract_len = len(item.extracted.summary)
        abstract_bonus = min(abstract_len / 500.0, 1.0)
        # Top venue: ×1.5 multiplier for accepted papers
        venue = item.raw.get("venue", "")
        venue_mult = 1.5 if venue else 1.0
        base = 1.0 + 0.1 * (contribs + methods) + 0.1 * tags + 0.2 * abstract_bonus
        return base * venue_mult

    return 1.0
