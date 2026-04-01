"""
All data source definitions for Claude Pulse.
Each source has: name, url, type, weight, category_hints
"""

SOURCES = [
    # ── Official Anthropic sources (highest weight) ───────────────────────────
    {
        "name": "Anthropic Blog",
        "url": "https://www.anthropic.com/rss.xml",
        "type": "rss",
        "weight": 0.9,
        "category_hints": ["model_release", "product_announcement"],
    },
    {
        "name": "Claude Code GitHub Releases",
        "url": "https://api.github.com/repos/anthropics/claude-code/releases",
        "type": "github_releases",
        "weight": 1.0,
        "category_hints": ["version_release", "hook_new", "slash_command", "settings_schema"],
    },
    {
        "name": "Claude Code GitHub Discussions",
        "url": "https://api.github.com/repos/anthropics/claude-code/issues?state=open&per_page=20",
        "type": "github_discussions",
        "weight": 0.6,
        "category_hints": ["community_tip", "hook_new", "slash_command"],
    },
    {
        "name": "Claude Code GitHub Issues",
        "url": "https://api.github.com/repos/anthropics/claude-code/issues?labels=enhancement&state=open&per_page=20",
        "type": "github_issues",
        "weight": 0.5,
        "category_hints": ["hook_new", "slash_command", "settings_schema"],
    },
    {
        "name": "Anthropic Docs Changelog",
        "url": "https://docs.anthropic.com/en/changelog",
        "type": "rss",
        "weight": 0.85,
        "category_hints": ["settings_schema", "claude_md_best_practice", "hook_new"],
    },
    {
        "name": "npm — @anthropic-ai/claude-code",
        "url": "https://registry.npmjs.org/%40anthropic-ai%2Fclaude-code",
        "type": "npm_api",
        "weight": 1.0,
        "category_hints": ["version_release"],
    },

    # ── Social / community (medium weight) ───────────────────────────────────
    {
        "name": "Hacker News — Claude Code",
        "url": "https://hn.algolia.com/api/v1/search_by_date?query=Claude+Code&tags=story&hitsPerPage=25",
        "type": "hn_api",
        "weight": 0.5,
        "category_hints": ["community_tip"],
    },
    {
        "name": "Hacker News — Anthropic",
        "url": "https://hn.algolia.com/api/v1/search_by_date?query=Anthropic&tags=story&hitsPerPage=20",
        "type": "hn_api",
        "weight": 0.5,
        "category_hints": ["model_release", "product_announcement"],
    },
    {
        "name": "Reddit r/ClaudeAI",
        "url": "https://www.reddit.com/r/ClaudeAI/new.rss",
        "type": "rss",
        "weight": 0.4,
        "category_hints": ["community_tip"],
    },
    {
        "name": "Reddit r/LocalLLaMA",
        "url": "https://www.reddit.com/r/LocalLLaMA/new.rss",
        "type": "rss",
        "weight": 0.4,
        "category_hints": ["community_tip"],
        "keyword_filter": ["claude", "anthropic"],
    },

    # ── Extended social sources (via social.py) ───────────────────────────────
    {
        "name": "Anthropic YouTube",
        "url": "",  # URL is hardcoded in social.py
        "type": "youtube_rss",
        "weight": 0.7,
        "category_hints": ["model_release", "product_announcement", "community_tip"],
    },
    {
        "name": "Bluesky — Claude/Anthropic",
        "url": "",  # URL built dynamically in social.py
        "type": "bluesky_api",
        "weight": 0.35,
        "category_hints": ["community_tip", "product_announcement"],
    },
    {
        "name": "Reddit r/MachineLearning",
        "url": "https://www.reddit.com/r/MachineLearning/new.rss",
        "type": "rss",
        "weight": 0.4,
        "keyword_filter": ["claude", "anthropic"],
        "category_hints": ["model_release", "community_tip"],
        "router": "social",
    },
    {
        "name": "Reddit r/artificial",
        "url": "https://www.reddit.com/r/artificial/new.rss",
        "type": "rss",
        "weight": 0.35,
        "keyword_filter": ["claude", "anthropic"],
        "category_hints": ["community_tip", "product_announcement"],
        "router": "social",
    },
    {
        "name": "Reddit r/ChatGPT",
        "url": "https://www.reddit.com/r/ChatGPT/new.rss",
        "type": "rss",
        "weight": 0.3,
        "keyword_filter": ["claude", "anthropic", "claude code"],
        "category_hints": ["community_tip"],
        "router": "social",
    },

    # ── Skills discovery (via skills_discovery.py) ────────────────────────────
    {
        "name": "GitHub Skills Discovery",
        "url": "",  # URL built dynamically in skills_discovery.py
        "type": "github_search",
        "weight": 0.8,
        "category_hints": ["skill_discovered"],
    },
]
