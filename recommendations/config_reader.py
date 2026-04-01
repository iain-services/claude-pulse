"""
Reads your current Claude Code configuration — never writes anything.

Reads:
  ~/.claude/settings.json
  ~/.claude/settings.local.json
  All ~/projects/*/CLAUDE.md files
  Installed claude-code version (via npm list or claude --version)
"""
import json
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

CLAUDE_DIR    = Path.home() / ".claude"
PROJECTS_DIR  = Path.home() / "projects"


def read_settings() -> dict:
    """Read ~/.claude/settings.json. Returns {} if missing or unreadable."""
    path = CLAUDE_DIR / "settings.json"
    try:
        return json.loads(path.read_text()) if path.exists() else {}
    except Exception as e:
        logger.warning("Could not read settings.json: %s", e)
        return {}


def read_settings_local() -> dict:
    path = CLAUDE_DIR / "settings.local.json"
    try:
        return json.loads(path.read_text()) if path.exists() else {}
    except Exception as e:
        logger.warning("Could not read settings.local.json: %s", e)
        return {}


def read_global_claude_md() -> str:
    path = CLAUDE_DIR / "CLAUDE.md"
    try:
        return path.read_text() if path.exists() else ""
    except Exception as e:
        logger.warning("Could not read global CLAUDE.md: %s", e)
        return ""


def read_project_claude_mds() -> dict[str, str]:
    """Return {project_name: content} for all ~/projects/*/CLAUDE.md files."""
    result = {}
    if not PROJECTS_DIR.exists():
        return result
    for md_path in PROJECTS_DIR.glob("*/CLAUDE.md"):
        project_name = md_path.parent.name
        try:
            result[project_name] = md_path.read_text()
        except Exception as e:
            logger.warning("Could not read %s: %s", md_path, e)
    return result


def get_installed_claude_version() -> str:
    """Return installed claude-code version string, or '' if not found."""
    import re
    for cmd in [
        ["claude", "--version"],
        ["npx", "@anthropic-ai/claude-code", "--version"],
    ]:
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if out.returncode == 0:
                text = out.stdout.strip()
                # Look for semver pattern like 1.2.3 or 0.2.106
                m = re.search(r"\b(\d+\.\d+\.\d+)\b", text)
                if m:
                    return m.group(1)
        except Exception:
            pass
    return ""


def get_current_model(settings: dict) -> str:
    return settings.get("model", "")


def get_configured_hooks(settings: dict) -> list[str]:
    """Return list of configured hook event types."""
    hooks = settings.get("hooks", {})
    if isinstance(hooks, dict):
        return list(hooks.keys())
    return []


def get_allowed_tools(settings: dict) -> list[str]:
    return settings.get("allowedTools", [])


def get_full_snapshot() -> dict:
    """Return everything needed by the recommendation engine in one call."""
    settings        = read_settings()
    settings_local  = read_settings_local()
    global_md       = read_global_claude_md()
    project_mds     = read_project_claude_mds()
    installed_ver   = get_installed_claude_version()

    return {
        "settings":          settings,
        "settings_local":    settings_local,
        "global_claude_md":  global_md,
        "project_claude_mds": project_mds,
        "installed_version": installed_ver,
        "current_model":     get_current_model(settings),
        "configured_hooks":  get_configured_hooks(settings),
        "allowed_tools":     get_allowed_tools(settings),
        # Combined text of all CLAUDE.md files for keyword searching
        "all_claude_md_text": global_md + "\n" + "\n".join(project_mds.values()),
    }
