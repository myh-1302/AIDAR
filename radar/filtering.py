"""Four-tier filtering pipeline: quality → dedup → scoring → capacity control."""

from __future__ import annotations

from radar.types import ProcessedItem, TierLevel

# Score thresholds (adjusted to match scoring formula scale)
# score = priority_factor × freshness × engagement × type_weight
# priority=1 paper: 1.0*1.0*1.7*1.5 = 2.55 → T1
# priority=3 paper: 0.33*1.0*1.7*1.5 = 0.85 → T2
# priority=5 model: 0.2*1.0*1.0*1.4 = 0.28 → T4
TIER1_THRESHOLD = 1.5   # Headlines: high-priority impactful items
TIER2_THRESHOLD = 0.8   # Notable: worth reading summary
TIER3_THRESHOLD = 0.3   # Archive: searchable but not in digest

# Maximum items in daily digest
MAX_DIGEST_ITEMS = 30


class FilterPipeline:
    """Four-tier filtering pipeline."""

    def __init__(self):
        pass

    def assign_tiers(self, items: list[ProcessedItem]) -> list[ProcessedItem]:
        """Assign tier levels based on scores. Mutates items in place."""
        for item in items:
            if item.score >= TIER1_THRESHOLD:
                item.tier = TierLevel.TIER_1
            elif item.score >= TIER2_THRESHOLD:
                item.tier = TierLevel.TIER_2
            elif item.score >= TIER3_THRESHOLD:
                item.tier = TierLevel.TIER_3
            else:
                item.tier = TierLevel.TIER_4
        return items

    def capacity_control(
        self, tier1: list[ProcessedItem], tier2: list[ProcessedItem],
    ) -> tuple[list[ProcessedItem], list[ProcessedItem]]:
        """Enforce daily digest capacity limit. TIER 1 never truncated."""
        total = len(tier1) + len(tier2)
        if total <= MAX_DIGEST_ITEMS:
            return tier1, tier2

        # TIER 1 always passes; truncate TIER 2
        available_for_tier2 = MAX_DIGEST_ITEMS - len(tier1)
        if available_for_tier2 <= 0:
            return tier1, []

        tier2_truncated = sorted(tier2, key=lambda x: x.score, reverse=True)[:available_for_tier2]
        return tier1, tier2_truncated

    def run(
        self, items: list[ProcessedItem],
    ) -> dict:
        """Run full filtering pipeline. Returns categorized items."""
        self.assign_tiers(items)

        tier1 = sorted(
            [i for i in items if i.tier == TierLevel.TIER_1],
            key=lambda x: x.score, reverse=True,
        )
        tier2 = sorted(
            [i for i in items if i.tier == TierLevel.TIER_2],
            key=lambda x: x.score, reverse=True,
        )
        tier3 = [i for i in items if i.tier == TierLevel.TIER_3]
        tier4 = [i for i in items if i.tier == TierLevel.TIER_4]

        tier1, tier2 = self.capacity_control(tier1, tier2)

        return {
            "tier1": tier1,
            "tier2": tier2,
            "tier3": tier3,
            "tier4": tier4,
        }
