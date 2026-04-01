"""
Assembles the digest context dict from DB items + recommendations.
"""
import re
from datetime import date, timedelta
from config.settings import RELEVANCE_EMAIL_MIN, RELEVANCE_ACTIONABLE_MIN, DIGEST_LOOKBACK_HOURS, CONVERGENCE_HOURS
from data.db import get_recent_items, get_trending_items, get_pending_recommendations

CATEGORY_LABELS = {
    "version_release":          "Version Release",
    "model_release":            "New Model",
    "hook_new":                 "New Hook",
    "hook_change":              "Hook Change",
    "slash_command":            "Slash Command",
    "mcp_server":               "MCP Server",
    "settings_schema":          "Settings / Config",
    "permissions_change":       "Permissions Change",
    "claude_md_best_practice":  "CLAUDE.md Best Practice",
    "skill_discovered":         "New Skill / Plugin",
    "product_announcement":     "Product Announcement",
    "bug_fix":                  "Bug Fix",
    "community_tip":            "Community Tip",
    "general":                  "General",
}

CATEGORY_ORDER = [
    "version_release", "model_release", "hook_new", "hook_change",
    "slash_command", "skill_discovered", "mcp_server", "settings_schema",
    "permissions_change", "claude_md_best_practice", "product_announcement",
    "bug_fix", "community_tip", "general",
]

CHANGE_TYPE_LABELS = {
    "install_update":    "Run in terminal",
    "settings_update":   "Update settings.json",
    "claude_md_addition": "Add to CLAUDE.md",
    "informational":     "For your awareness",
}


def _collapse_version_releases(items: list[dict]) -> list[dict]:
    """
    Collapse consecutive Claude Code patch releases into a single summary item.

    When multiple version_release items from npm/GitHub exist for the same
    week, replace them with one representative item that shows the range
    (e.g. "v2.1.75 → v2.1.88 (14 patch releases)") plus the latest changelog.
    Non-version items and single releases are passed through unchanged.
    """
    _semver = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")

    version_items = [i for i in items if i.get("category") == "version_release"]
    other_items   = [i for i in items if i.get("category") != "version_release"]

    if len(version_items) <= 1:
        return items

    # Parse versions — keep only items where we can extract a semver
    parsed = []
    for item in version_items:
        m = _semver.search(item.get("title", ""))
        if m:
            parsed.append((tuple(int(x) for x in m.groups()), item))

    if not parsed:
        return items

    parsed.sort(key=lambda x: x[0])
    oldest_ver, oldest_item = parsed[0]
    newest_ver, newest_item = parsed[-1]

    v_old = f"v{'.'.join(str(x) for x in oldest_ver)}"
    v_new = f"v{'.'.join(str(x) for x in newest_ver)}"
    n     = len(parsed)

    if v_old == v_new:
        # Only one unique version — just use it
        return [newest_item] + other_items

    summary_item = dict(newest_item)  # base on latest (has newest changelog)
    summary_item["title"] = (
        f"Claude Code {v_old} → {v_new} ({n} patch release{'s' if n > 1 else ''} this week)"
    )
    # Prepend a one-liner so readers know this is a collapsed range
    existing_content = newest_item.get("content_text") or ""
    summary_item["content_text"] = (
        f"[Collapsed from {n} individual patch releases. Showing latest changelog.]\n\n"
        + existing_content
    )

    return [summary_item] + other_items


def build_digest(run_date: date) -> dict:
    raw_items  = get_recent_items(hours=DIGEST_LOOKBACK_HOURS, min_relevance=RELEVANCE_EMAIL_MIN)
    items      = _collapse_version_releases(raw_items)
    raw_trend  = get_trending_items(hours=CONVERGENCE_HOURS)
    trending   = _collapse_version_releases(raw_trend)
    pending    = get_pending_recommendations()

    actionable = [i for i in items if i["relevance_score"] >= RELEVANCE_ACTIONABLE_MIN]
    community  = [i for i in items if i["relevance_score"] < RELEVANCE_ACTIONABLE_MIN
                  and i.get("category") not in ("skill_discovered",)]
    skills     = [i for i in items if i.get("category") == "skill_discovered"]

    # Group actionable items by category for the "What's New" section
    grouped = {}
    for item in actionable:
        cat = item.get("category") or "general"
        grouped.setdefault(cat, []).append(item)

    ordered_groups = [
        {
            "category": cat,
            "label":    CATEGORY_LABELS.get(cat, cat.replace("_", " ").title()),
            "entries":  grouped[cat],
        }
        for cat in CATEGORY_ORDER
        if cat in grouped
    ]

    # Enrich pending recommendations with human-readable change type labels
    for rec in pending:
        rec["change_type_label"] = CHANGE_TYPE_LABELS.get(
            rec.get("change_type", ""), rec.get("change_type", "")
        )

    # Split recommendations by change type for template rendering
    recs_action    = [r for r in pending if r.get("change_type") != "informational"]
    recs_info      = [r for r in pending if r.get("change_type") == "informational"]

    week_start = run_date - timedelta(days=6)
    week_label = f"{week_start.strftime('%-d %b')} – {run_date.strftime('%-d %b %Y')}"

    return {
        "run_date":          run_date.strftime("%-d %B %Y"),
        "run_date_iso":      run_date.isoformat(),
        "run_year":          run_date.year,
        "week_label":        week_label,
        "n_items":           len(items),
        "n_actionable":      len(actionable),
        "n_recommendations": len(pending),
        "n_trending":        len(trending),
        "n_skills":          len(skills),
        "grouped":           ordered_groups,
        "community":         community[:12],
        "skills":            skills[:10],
        "trending":          trending[:8],
        "recommendations":   pending,
        "recs_action":       recs_action[:10],
        "recs_info":         recs_info[:10],
        "all_items":         items,
    }
