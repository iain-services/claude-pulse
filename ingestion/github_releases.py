"""GitHub Releases API ingestion — anthropics/claude-code."""
import logging
import requests
from config.settings import GITHUB_TOKEN
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)
SOURCE = "Claude Code GitHub Releases"


def ingest(source: dict) -> int:
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    try:
        resp = requests.get(source["url"], headers=headers, timeout=15)
        resp.raise_for_status()
        releases = resp.json()
        new = 0
        for r in releases:
            title   = r.get("name") or r.get("tag_name", "")
            url     = r.get("html_url", "")
            body    = r.get("body", "") or ""
            pub     = r.get("published_at", "") or r.get("created_at", "")
            item_id = str(r.get("id", url))

            if not title:
                continue

            # Combine title + body for categorisation
            cat = categorise(title, body, source["category_hints"])
            rel = score(source["weight"], cat)
            added = upsert_item(SOURCE, item_id, title, url, body[:2000], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", SOURCE, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", SOURCE, e)
        return 0
