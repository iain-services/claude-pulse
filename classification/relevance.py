"""
Relevance scoring — returns a 0.0–1.0 score for each item.
Higher score = more actionable / important for your Claude Code setup.
"""
import math

# How much each category matters to your daily Claude Code workflow
CATEGORY_MULTIPLIERS = {
    "version_release":          1.0,
    "model_release":            1.0,
    "hook_new":                 1.0,
    "hook_change":              0.9,
    "slash_command":            0.9,
    "skill_discovered":         0.85,
    "mcp_server":               0.8,
    "settings_schema":          0.8,
    "permissions_change":       0.8,
    "claude_md_best_practice":  0.7,
    "product_announcement":     0.7,
    "bug_fix":                  0.6,
    "community_tip":            0.4,
    "general":                  0.3,
}


def _star_boost(stars: int) -> float:
    """
    Bounded log-scale boost for repo popularity. No boost below 1000 stars
    so low-signal repos can't game their way to actionable. Caps at +0.2.
        1000★  → 0.00
        5000★  → 0.07
        10000★ → 0.10
        38000★ → 0.16
        100000★+ → 0.20 (cap)
    """
    if stars < 1000:
        return 0.0
    return min(0.2, (math.log10(stars) - 3) / 10)


def score(source_weight: float, category: str, stars: int = 0) -> float:
    """Compute relevance score from source weight × category multiplier (+ optional star boost)."""
    multiplier = CATEGORY_MULTIPLIERS.get(category, 0.3)
    base = source_weight * multiplier
    if stars > 0:
        base += _star_boost(stars)
    return round(min(1.0, base), 3)
