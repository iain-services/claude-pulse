"""
Claude Pulse — configuration.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# ── Paths ────────────────────────────────────────────────────────────────────
PROJECT_DIR   = Path(__file__).parent.parent
DB_PATH       = Path.home() / ".claude" / "pulse" / "pulse.db"
LOG_DIR       = Path.home() / ".claude" / "pulse" / "logs"
DIGEST_DIR    = PROJECT_DIR / "data" / "digests"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
DIGEST_DIR.mkdir(parents=True, exist_ok=True)

# ── Email ────────────────────────────────────────────────────────────────────
GMAIL_ADDRESS     = os.getenv("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
PULSE_RECIPIENT   = os.getenv("PULSE_RECIPIENT", "")

EMAIL_SUBJECT_TEMPLATE = "Claude Pulse | Week of {date} | {n_items} updates, {n_actionable} actionable"

# ── GitHub ───────────────────────────────────────────────────────────────────
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# ── Bluesky (optional — enables social search) ───────────────────────────────
# Generate app password at: https://bsky.app/settings/app-passwords
BSKY_HANDLE       = os.getenv("BSKY_HANDLE", "")       # e.g. yourname.bsky.social
BSKY_APP_PASSWORD = os.getenv("BSKY_APP_PASSWORD", "")

# ── Relevance thresholds ─────────────────────────────────────────────────────
RELEVANCE_EMAIL_MIN      = 0.4   # Items below this are stored but not emailed
RELEVANCE_ACTIONABLE_MIN = 0.7   # Items above this get "actionable" flag in digest

# ── Data retention (days) ────────────────────────────────────────────────────
RETAIN_ITEMS_DAYS   = 30   # Keep a month so weekly digest always has a full week to draw from
RETAIN_DIGESTS_DAYS = 365

# ── Digest window ────────────────────────────────────────────────────────────
DIGEST_LOOKBACK_HOURS = 168   # 7 days — weekly report
CONVERGENCE_HOURS     = 168   # trending = same topic across 3+ sources in 7 days

# ── HN / Reddit filters ──────────────────────────────────────────────────────
HN_MIN_POINTS    = 10
REDDIT_KEYWORDS  = ["claude", "anthropic", "claude code", "mcp", "claude.ai"]
