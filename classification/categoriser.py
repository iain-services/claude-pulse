"""
Tags each item with a category based on keyword matching.
Categories map directly to recommendation types in Phase 2.
"""

CATEGORY_RULES = [
    ("version_release",        ["released", "v0.", "v1.", "v2.", "v3.", "npm", "update available", "new version"]),
    ("model_release",          ["claude-opus", "claude-sonnet", "claude-haiku", "new model", "model release", "claude 4", "claude 3", "claude-opus-4", "claude-sonnet-4"]),
    ("hook_new",               ["new hook", "hook added", "posttooluse", "pretooluse", "postcompact", "notification hook", "stop hook"]),
    ("hook_change",            ["hook change", "hook update", "hook breaking", "hook field"]),
    ("slash_command",          ["slash command", "/doctor", "/review", "/commit", "/init", "new command", "new skill", "new /", "skill added"]),
    ("mcp_server",             ["mcp server", "mcp integration", "model context protocol", "mcp tool", "new mcp"]),
    ("settings_schema",        ["settings.json", "settings schema", "new field", "autoapprove", "permission", "allowedtools"]),
    ("permissions_change",     ["permission change", "tool permission", "bash permission", "allowedtools"]),
    ("claude_md_best_practice",["claude.md", "claudemd", "memory file", "project context", "instructions file", "system prompt"]),
    ("skill_discovered",       ["claude-code skill", "claude code plugin", "claude code tool", "claude code extension"]),
    ("bug_fix",                ["bug fix", "fixed", "crash", "regression", "patch", "hotfix"]),
    ("community_tip",          ["tip", "trick", "workflow", "til ", "how i use", "pro tip", "useful", "hack"]),
    ("product_announcement",   ["launch", "announce", "introducing", "new feature", "generally available", "beta", "preview"]),
]

DEFAULT_CATEGORY = "general"


def categorise(title: str, body: str, hints: list[str] = None) -> str:
    """Return the best-matching category for this item."""
    text = (title + " " + (body or "")).lower()

    for category, keywords in CATEGORY_RULES:
        if any(kw in text for kw in keywords):
            return category

    # Fall back to hint from source definition
    if hints:
        return hints[0]

    return DEFAULT_CATEGORY
