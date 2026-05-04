"""
Skills discovery — searches GitHub for new Claude Code skills, plugins, and tools.

Uses GitHub search API (unauthenticated = 10 req/min, authenticated = 30 req/min).
Discovers repos tagged with 'claude-code' topic or matching 'claude-code skill' queries.
"""
import logging
import requests
from config.settings import GITHUB_TOKEN
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"

# Queries to discover new skills and tools.
# Deliberately narrow — the broad "CLAUDE.md skill in:readme" query pulled false
# positives like xonsh and egapro. Queries now target repos that are explicitly
# about claude-code tooling (topic tag, or name/description match with high signal).
DISCOVERY_QUERIES = [
    {"q": "topic:claude-code",                        "sort": "updated", "order": "desc", "per_page": 25},
    {"q": "topic:claude-code-skills",                 "sort": "updated", "order": "desc", "per_page": 15},
    {"q": "claude-code skill in:name,description",    "sort": "updated", "order": "desc", "per_page": 15},
    {"q": "claude-code plugin in:name,description",   "sort": "updated", "order": "desc", "per_page": 15},
    {"q": "claude-code hook in:name,description",     "sort": "updated", "order": "desc", "per_page": 10},
    {"q": "SKILL.md claude-code in:name,description", "sort": "updated", "order": "desc", "per_page": 10},
]

# Well-known repos to exclude from "newly discovered" surfacing
KNOWN_REPOS = {
    "anthropics/claude-code",
    "anthropics/anthropic-cookbook",
    "anthropics/anthropic-sdk-python",
    "anthropics/anthropic-sdk-typescript",
}

# Minimum stars — raised from 5 to 20 to filter low-signal noise repos
MIN_STARS = 20

# Keywords that must appear in name, description, or topics for a repo to qualify.
# Prevents false positives from broad topic matches (e.g. repos that happen to have
# a CLAUDE.md but are unrelated to Claude Code tooling).
_QUALITY_TERMS = {
    "claude", "claude-code", "anthropic", "skill", "skills", "plugin", "hook",
    "mcp", "slash", "command", "agent", "workflow", "tool",
}


def _is_relevant_repo(full_name: str, desc: str, topics: list[str]) -> bool:
    """Return True if the repo is plausibly a Claude Code skill/plugin/tool."""
    searchable = (full_name + " " + (desc or "") + " " + " ".join(topics)).lower()
    return any(term in searchable for term in _QUALITY_TERMS)


def _get_headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def ingest(source: dict) -> int:
    source_name = source["name"]
    new = 0
    seen_ids = set()

    for query_params in DISCOVERY_QUERIES:
        try:
            resp = requests.get(
                GITHUB_SEARCH_URL,
                params=query_params,
                headers=_get_headers(),
                timeout=20,
            )
            # Respect rate limit headers
            if resp.status_code == 403:
                logger.warning("%s: GitHub rate limit hit — skipping remaining queries", source_name)
                break
            resp.raise_for_status()

            items = resp.json().get("items", [])
            for repo in items:
                repo_id   = str(repo.get("id", ""))
                full_name = repo.get("full_name", "")
                stars     = repo.get("stargazers_count", 0)
                url       = repo.get("html_url", "")
                desc      = repo.get("description", "") or ""
                pushed_at = repo.get("pushed_at", "")
                topics    = repo.get("topics", [])

                # Skip known repos, low-star, duplicates, and irrelevant repos
                if full_name in KNOWN_REPOS:
                    continue
                if stars < MIN_STARS:
                    continue
                if repo_id in seen_ids:
                    continue
                if not _is_relevant_repo(full_name, desc, topics):
                    continue
                seen_ids.add(repo_id)

                title = f"{full_name} ({stars}★)"
                content = f"{desc} | Topics: {', '.join(topics)}" if topics else desc

                cat   = "skill_discovered"
                rel   = score(source["weight"], cat, stars=stars)
                added = upsert_item(source_name, repo_id, title, url, content[:500], pushed_at, cat, rel)
                if added:
                    new += 1
                    logger.debug("New skill discovered: %s (%d★)", full_name, stars)

        except Exception as e:
            logger.warning("%s query failed (%s): %s", source_name, query_params.get("q", ""), e)

    logger.info("%s: %d new skills/repos discovered", source_name, new)
    return new
