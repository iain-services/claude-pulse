"""
Recommendation engine — maps classified items to actionable proposals.

For each item, the engine:
  1. Reads the current Claude config snapshot
  2. Checks whether the item is already reflected in your setup
  3. If not, generates a concrete proposal (copy-paste text or command)
  4. Stores it in the recommendations table

Change types:
  install_update    — run `npm update -g @anthropic-ai/claude-code`
  settings_update   — add/change a field in settings.json
  claude_md_addition — add a block to your CLAUDE.md
  informational     — no action needed, worth knowing
"""
import logging
import re
from data.db import insert_recommendation, get_pending_recommendations

logger = logging.getLogger(__name__)


# ── Generators — one per category ────────────────────────────────────────────

def _gen_version_release(item: dict, snapshot: dict) -> list[dict]:
    """New Claude Code version on npm."""
    installed = snapshot.get("installed_version", "")
    # Extract version hint from title
    title = item.get("title", "")
    recs = []

    if installed:
        summary = (
            f"New Claude Code version available. "
            f"You're on {installed or 'unknown'}. "
            f"Source: {item['source']}"
        )
    else:
        summary = f"New Claude Code version detected. Source: {item['source']}"

    recs.append({
        "summary":      summary,
        "change_type":  "install_update",
        "proposal_text": "npm update -g @anthropic-ai/claude-code",
        "target_file":  "terminal",
    })
    return recs


def _gen_model_release(item: dict, snapshot: dict) -> list[dict]:
    """New Claude model available."""
    current_model = snapshot.get("current_model", "")
    title = item.get("title", "").lower()

    # Try to extract the new model name from the title
    new_model = ""
    for candidate in ["claude-opus-4", "claude-sonnet-4", "claude-haiku-4",
                       "claude-opus-4-5", "claude-sonnet-4-5", "claude-haiku-4-5",
                       "claude-opus-4-6", "claude-sonnet-4-6", "claude-haiku-4-6"]:
        if candidate in title:
            new_model = candidate
            break

    proposal = ""
    if new_model and new_model != current_model:
        proposal = (
            f'// In ~/.claude/settings.json — change "model" field:\n'
            f'{{"model": "{new_model}"}}'
        )

    return [{
        "summary":      f"New model released: {item['title']}. Current model: {current_model or 'not set'}.",
        "change_type":  "settings_update" if proposal else "informational",
        "proposal_text": proposal or "Review release notes and update model in settings.json if desired.",
        "target_file":  "~/.claude/settings.json" if proposal else "",
    }]


def _gen_hook_new(item: dict, snapshot: dict) -> list[dict]:
    """New hook type available."""
    configured_hooks = snapshot.get("configured_hooks", [])
    title = item.get("title", "")
    all_md = snapshot.get("all_claude_md_text", "").lower()

    # Identify hook type from title
    hook_type = ""
    for ht in ["PostToolUse", "PreToolUse", "PostCompact", "Notification", "Stop"]:
        if ht.lower() in title.lower():
            hook_type = ht
            break

    already_configured = hook_type and hook_type in configured_hooks
    already_in_md = hook_type and hook_type.lower() in all_md

    if already_configured:
        return [{
            "summary":      f"Hook type '{hook_type}' announced — you already have it configured.",
            "change_type":  "informational",
            "proposal_text": f"Your existing {hook_type} hook may benefit from reviewing the new capabilities.",
            "target_file":  "",
        }]

    proposal_settings = ""
    proposal_md = ""
    if hook_type:
        proposal_settings = (
            f'// Add to ~/.claude/settings.json "hooks" section:\n'
            f'"hooks": {{\n'
            f'  "{hook_type}": [\n'
            f'    {{\n'
            f'      "matcher": "",\n'
            f'      "hooks": [\n'
            f'        {{"type": "command", "command": "# your command here"}}\n'
            f'      ]\n'
            f'    }}\n'
            f'  ]\n'
            f'}}'
        )
        if not already_in_md:
            proposal_md = (
                f"## {hook_type} Hook\n\n"
                f"- Configured in `~/.claude/settings.json` under `hooks.{hook_type}`\n"
                f"- See: {item.get('url', '')}\n"
            )

    recs = [{
        "summary":      f"New hook type available: {hook_type or title}. Not yet configured.",
        "change_type":  "settings_update",
        "proposal_text": proposal_settings or f"Review {item.get('url', '')} and add to settings.json hooks.",
        "target_file":  "~/.claude/settings.json",
    }]
    if proposal_md:
        recs.append({
            "summary":      f"Document the new {hook_type} hook in your CLAUDE.md",
            "change_type":  "claude_md_addition",
            "proposal_text": proposal_md,
            "target_file":  "~/.claude/CLAUDE.md",
        })
    return recs


def _gen_slash_command(item: dict, snapshot: dict) -> list[dict]:
    """New slash command or skill available."""
    title = item.get("title", "")
    all_md = snapshot.get("all_claude_md_text", "").lower()

    # Extract command name
    cmd_name = ""
    import re
    m = re.search(r"(/\w+)", title)
    if m:
        cmd_name = m.group(1)

    already_in_md = cmd_name and cmd_name.lower() in all_md

    if already_in_md:
        return [{
            "summary":      f"Slash command {cmd_name} mentioned in your CLAUDE.md already.",
            "change_type":  "informational",
            "proposal_text": "Your CLAUDE.md already references this command.",
            "target_file":  "",
        }]

    proposal = ""
    if cmd_name:
        proposal = (
            f"## {cmd_name}\n\n"
            f"- New slash command: `{cmd_name}`\n"
            f"- {item.get('content_text', '')[:150]}\n"
            f"- Source: {item.get('url', '')}\n"
        )

    return [{
        "summary":      f"New slash command: {cmd_name or title}. Not documented in your CLAUDE.md.",
        "change_type":  "claude_md_addition",
        "proposal_text": proposal or f"Add {title} to your CLAUDE.md. See: {item.get('url', '')}",
        "target_file":  "~/.claude/CLAUDE.md",
    }]


def _gen_mcp_server(item: dict, snapshot: dict) -> list[dict]:
    """New MCP server available."""
    settings = snapshot.get("settings", {})
    mcp_servers = settings.get("mcpServers", {})
    title = item.get("title", "")

    return [{
        "summary":      f"New MCP server: {title}. You have {len(mcp_servers)} MCP server(s) configured.",
        "change_type":  "informational",
        "proposal_text": (
            f"Review {item.get('url', '')} to assess whether this MCP server is useful for your workflow.\n"
            f"Add to ~/.claude/settings.json under 'mcpServers' if desired."
        ),
        "target_file":  "~/.claude/settings.json",
    }]


def _gen_settings_schema(item: dict, snapshot: dict) -> list[dict]:
    """New settings.json field or schema change."""
    return [{
        "summary":      f"Settings schema change: {item['title']}",
        "change_type":  "settings_update",
        "proposal_text": (
            f"Review your ~/.claude/settings.json against the new schema.\n"
            f"See: {item.get('url', '')}\n"
            f"Docs: https://docs.anthropic.com/en/docs/claude-code/settings"
        ),
        "target_file":  "~/.claude/settings.json",
    }]


def _gen_claude_md_best_practice(item: dict, snapshot: dict) -> list[dict]:
    """New CLAUDE.md best practice surfaced."""
    all_md = snapshot.get("all_claude_md_text", "").lower()
    title = item.get("title", "")
    content = item.get("content_text", "")

    # Check if the topic is already in CLAUDE.md
    keywords = [w for w in title.lower().split() if len(w) > 4]
    already_covered = sum(1 for kw in keywords if kw in all_md) >= 2

    if already_covered:
        return [{
            "summary":      f"CLAUDE.md best practice: {title} — likely already covered in your files.",
            "change_type":  "informational",
            "proposal_text": f"Review: {item.get('url', '')}",
            "target_file":  "",
        }]

    return [{
        "summary":      f"CLAUDE.md best practice not in your files: {title}",
        "change_type":  "claude_md_addition",
        "proposal_text": (
            f"## Suggested addition to ~/.claude/CLAUDE.md\n\n"
            f"Based on: {title}\n"
            f"Source: {item.get('url', '')}\n\n"
            f"{content[:300] if content else 'See source link for details.'}"
        ),
        "target_file":  "~/.claude/CLAUDE.md",
    }]


def _gen_skill_discovered(item: dict, snapshot: dict) -> list[dict]:
    """
    New Claude Code skill/plugin discovered on GitHub.

    A skill is "high-signal" (auto-actionable) when it BOTH trends across multiple
    sources AND has substantial GitHub traction. Without both signals, it stays
    informational so noisy single-source discoveries don't clutter the action list.
    """
    title = item.get("title", "")
    # Extract skill name (repo name) — strip trailing "(12345★)" if present
    repo_part = title.split(" ")[0] if " " in title else title
    skill_name = repo_part.split("/")[-1] if "/" in repo_part else repo_part

    # Extract star count from title (format: "owner/repo (12345★)")
    stars = 0
    m = re.search(r"\((\d+)★\)", title)
    if m:
        stars = int(m.group(1))

    is_trending = bool(item.get("trending", 0))
    high_signal = is_trending and stars >= 5000

    if high_signal:
        summary = f"⭐ Trending high-signal skill ({stars:,}★, multi-source): {title}"
        change_type = "install_update"
    else:
        summary = f"New Claude Code skill available: {title}"
        change_type = "informational"

    return [{
        "summary":      summary,
        "change_type":  change_type,
        "proposal_text": (
            f"New skill repo: {item.get('url', '')}\n"
            f"Description: {item.get('content_text', '')[:200]}\n\n"
            f"To install, follow the repo's README. Typically:\n"
            f"  git clone {item.get('url', '')} ~/.claude/skills/{skill_name}"
        ),
        "target_file":  "",
    }]


# ── Dispatch map ──────────────────────────────────────────────────────────────

GENERATORS = {
    "version_release":          _gen_version_release,
    "model_release":            _gen_model_release,
    "hook_new":                 _gen_hook_new,
    "slash_command":            _gen_slash_command,
    "mcp_server":               _gen_mcp_server,
    "settings_schema":          _gen_settings_schema,
    "claude_md_best_practice":  _gen_claude_md_best_practice,
    "skill_discovered":         _gen_skill_discovered,
}

# Categories that always generate a recommendation if relevance ≥ threshold
ALWAYS_RECOMMEND = {
    "version_release", "model_release", "hook_new", "hook_change",
    "slash_command", "settings_schema", "skill_discovered",
}

# For these categories, only generate recommendations from authoritative sources
# Community posts (HN, Reddit) mentioning versions don't warrant install actions
AUTHORITATIVE_ONLY_CATEGORIES = {"version_release", "model_release"}
AUTHORITATIVE_SOURCES = {
    "npm — @anthropic-ai/claude-code",
    "Claude Code GitHub Releases",
    "Anthropic Blog",
    "Anthropic Docs Changelog",
}


def _item_already_has_recommendation(item_id: int) -> bool:
    """Return True if any recommendation already exists for this item (any status)."""
    from data.db import get_connection
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM recommendations WHERE item_id = ?", (item_id,)
    ).fetchone()[0]
    conn.close()
    return count > 0


def generate_recommendations(items: list[dict], snapshot: dict) -> int:
    """
    For each high-relevance item, generate and store recommendations.
    Idempotent — skips items that already have recommendations.
    Returns count of new recommendations created.
    """
    from config.settings import RELEVANCE_ACTIONABLE_MIN

    created = 0
    for item in items:
        category = item.get("category", "general")
        relevance = item.get("relevance_score", 0.0)

        # Only generate for actionable items, or always-recommend categories
        if relevance < RELEVANCE_ACTIONABLE_MIN and category not in ALWAYS_RECOMMEND:
            continue

        generator = GENERATORS.get(category)
        if not generator:
            continue

        # For version/model releases, only trust authoritative sources — not community posts
        if category in AUTHORITATIVE_ONLY_CATEGORIES:
            source = item.get("source", "")
            if source not in AUTHORITATIVE_SOURCES:
                continue

        # Skip if this item already has recommendations (idempotency)
        if _item_already_has_recommendation(item["id"]):
            continue

        try:
            proposals = generator(item, snapshot)
        except Exception as e:
            logger.warning("Recommendation generator failed for item %d: %s", item["id"], e)
            continue

        for p in proposals:
            try:
                insert_recommendation(
                    item_id=item["id"],
                    category=category,
                    summary=p["summary"],
                    change_type=p["change_type"],
                    proposal_text=p["proposal_text"],
                    target_file=p["target_file"],
                )
                created += 1
                logger.debug("Recommendation created for item %d (%s)", item["id"], category)
            except Exception as e:
                logger.warning("Failed to store recommendation: %s", e)

    logger.info("Generated %d new recommendations", created)
    return created
