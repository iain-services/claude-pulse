"""
Cross-platform convergence detection.

A topic is "trending" when the same specific subject surfaces across DIFFERENT
PLATFORM TYPES within the lookback window — not merely across different sources
within the same platform.

Platform types:
  official   — GitHub Releases, npm, Anthropic Docs, Anthropic Blog
  developer  — GitHub Issues, GitHub Discussions
  social     — Reddit, Bluesky, HN, YouTube

Trending = a keyword spans items from 2+ different platform types AND at least
one of those types is "social" (community is discussing it) or "official"
(Anthropic shipped it). This prevents GitHub-internal chatter from appearing
to be a cross-platform event.

Algorithm:
  1. Fetch all items from the lookback window
  2. Extract normalised, domain-stop-word-filtered keywords from title + content
  3. For each keyword, determine which platform TYPES it spans
  4. Keywords spanning 2+ distinct platform types where one is official/social
     are flagged as "cross-platform"
  5. All items containing a cross-platform keyword are marked trending

Bug fixed from original: the original code checked len(trending_item_ids[item_id])
which was always 1 (an item has exactly one source). Nothing could ever trend.
"""
import logging
import re
from collections import defaultdict
from data.db import get_recent_items, mark_trending

logger = logging.getLogger(__name__)

# Map source names → platform type.
# Items from the same type are treated as one "platform" for convergence purposes.
SOURCE_PLATFORM_TYPE: dict[str, str] = {
    "Claude Code GitHub Releases":     "official",
    "npm — @anthropic-ai/claude-code": "official",
    "Anthropic Docs Changelog":        "official",
    "Anthropic Blog":                  "official",
    "Claude Code GitHub Issues":       "developer",
    "Claude Code GitHub Discussions":  "developer",
    "GitHub Skills Discovery":         "community",
    "Hacker News — Claude Code":       "social",
    "Hacker News — Anthropic":         "social",
    "Reddit r/ClaudeAI":               "social",
    "Reddit r/LocalLLaMA":             "social",
    "Reddit r/MachineLearning":        "social",
    "Reddit r/artificial":             "social",
    "Reddit r/ChatGPT":                "social",
    "Bluesky — Claude/Anthropic":      "social",
    "YouTube — Anthropic":             "social",
}

# Generic English + Claude-Code-domain stop words.
# Domain words (claude, code, agent…) appear in virtually every item and carry
# no signal for distinguishing trending topics from background noise.
STOP_WORDS = {
    # English function words
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "from", "by", "is", "are", "was", "were", "be", "been",
    "has", "have", "had", "this", "that", "it", "its", "how", "why",
    "what", "when", "who", "will", "can", "just", "use", "using", "used",
    "more", "also", "like", "your", "you", "not", "now", "all", "get",
    "would", "could", "should", "think", "know", "make", "take", "come",
    "does", "dont", "isnt", "arent", "hasnt", "havent", "didnt",
    "about", "after", "before", "while", "which", "other", "there",
    "their", "these", "those", "some", "such", "each", "every",
    # Claude Code domain — ubiquitous, zero signal
    "claude", "code", "anthropic", "model", "models", "llms", "llm",
    "agent", "agents", "tool", "tools", "prompt", "prompts",
    "open", "source", "data", "https", "http", "github", "repo",
    "version", "release", "releases", "released", "update", "updates",
    "added", "adds", "fixes", "fixed", "support", "supported",
    "file", "files", "session", "context", "window", "output", "input",
    "build", "built", "building", "project", "projects", "tokens",
    "auto", "running", "install", "installed", "setup", "config",
    "python", "javascript", "typescript", "node", "yarn", "tasks",
    "work", "works", "working", "help", "need", "want", "look",
    "good", "great", "better", "makes", "error", "issue", "issues",
    "changed", "change", "where", "over", "text", "user", "users",
    "request", "response", "server", "client", "chat", "message",
    "system", "available", "feature", "features", "usage", "coding",
}

MIN_KW_LEN = 5

# Require a keyword to span at least this many DISTINCT platform types
TRENDING_TYPE_THRESHOLD = 2

# At least one of these platform types must be present in a trending cluster
# (prevents developer↔community chatter from appearing cross-platform)
ANCHOR_TYPES = {"official", "social"}


def _normalise(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z0-9]+", text.lower())
    return {w for w in words if len(w) >= MIN_KW_LEN and w not in STOP_WORDS}


def _item_keywords(item: dict) -> set[str]:
    title   = item.get("title", "")
    content = item.get("content_text", "") or ""
    # Double the title so title-derived keywords rank higher in overlap detection
    return _normalise(title + " " + title + " " + content[:300])


def _platform_type(source: str) -> str:
    return SOURCE_PLATFORM_TYPE.get(source, "other")


def detect_trending(hours: int = 168) -> int:
    """
    Run convergence detection on recent items. Mark trending items in DB.
    Returns number of items marked as trending.
    """
    items = get_recent_items(hours=hours, min_relevance=0.0)
    if not items:
        return 0

    # Build keyword → [(item_id, source, platform_type), ...]
    kw_to_items: dict[str, list[tuple[int, str, str]]] = defaultdict(list)

    for item in items:
        kws  = _item_keywords(item)
        src  = item["source"]
        ptype = _platform_type(src)
        for kw in kws:
            kw_to_items[kw].append((item["id"], src, ptype))

    # Find keywords that span 2+ distinct platform types AND include an anchor type
    cross_platform_kws: dict[str, set[str]] = {}  # kw → set of source names
    for kw, occurrences in kw_to_items.items():
        ptypes  = {pt for _, _, pt in occurrences}
        sources = {src for _, src, _ in occurrences}
        if len(ptypes) >= TRENDING_TYPE_THRESHOLD and ptypes & ANCHOR_TYPES:
            cross_platform_kws[kw] = sources

    if not cross_platform_kws:
        logger.info("Convergence detection: no cross-platform trends found")
        return 0

    # Mark items that contain any cross-platform keyword as trending
    item_trend_info: dict[int, dict] = {}
    for kw, sources in cross_platform_kws.items():
        for item_id, _, _ in kw_to_items[kw]:
            if item_id not in item_trend_info:
                item_trend_info[item_id] = {"sources": set(), "keywords": set()}
            item_trend_info[item_id]["sources"].update(sources)
            item_trend_info[item_id]["keywords"].add(kw)

    marked = 0
    for item_id, info in item_trend_info.items():
        trend_sources_str = " | ".join(sorted(info["sources"]))
        mark_trending(item_id, trend_sources_str)
        marked += 1
        logger.debug(
            "Marked trending: item %d | keywords: %s | sources: %s",
            item_id, info["keywords"], trend_sources_str,
        )

    logger.info(
        "Convergence: %d items trending | %d cross-platform keywords | %d distinct kws",
        marked, len(cross_platform_kws), len(cross_platform_kws),
    )
    return marked
