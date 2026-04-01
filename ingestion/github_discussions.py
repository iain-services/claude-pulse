"""GitHub Discussions + Issues ingestion — anthropics/claude-code."""
import logging
import requests
from config.settings import GITHUB_TOKEN
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def ingest(source: dict) -> int:
    source_name = source["name"]
    try:
        resp = requests.get(source["url"], headers=_headers(), timeout=15)
        resp.raise_for_status()
        items = resp.json()
        new = 0
        for item in items:
            title   = item.get("title", "").strip()
            url     = item.get("html_url", "") or item.get("url", "")
            body    = item.get("body", "") or ""
            pub     = item.get("created_at", "")
            item_id = str(item.get("id", url))
            reactions = (item.get("reactions", {}) or {}).get("total_count", 0)

            if not title:
                continue
            # Filter low-engagement discussions
            if "discussions" in source["url"] and reactions < 3:
                continue

            cat   = categorise(title, body, source["category_hints"])
            rel   = score(source["weight"], cat)
            added = upsert_item(source_name, item_id, title, url, body[:1000], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", source_name, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", source_name, e)
        return 0
