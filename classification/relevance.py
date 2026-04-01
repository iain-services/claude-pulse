"""
Relevance scoring — returns a 0.0–1.0 score for each item.
Higher score = more actionable / important for your Claude Code setup.
"""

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


def score(source_weight: float, category: str) -> float:
    """Compute relevance score from source weight × category multiplier."""
    multiplier = CATEGORY_MULTIPLIERS.get(category, 0.3)
    return round(min(1.0, source_weight * multiplier), 3)
