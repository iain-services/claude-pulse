"""Hacker News Algolia API ingestion."""
import logging
import requests
from config.settings import HN_MIN_POINTS
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)


def ingest(source: dict) -> int:
    source_name = source["name"]
    try:
        resp = requests.get(source["url"], timeout=15)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        new = 0
        for hit in hits:
            title   = (hit.get("title") or "").strip()
            url     = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
            text    = hit.get("story_text") or ""
            pub     = hit.get("created_at", "")
            item_id = str(hit.get("objectID", ""))
            points  = hit.get("points") or 0

            if not title or points < HN_MIN_POINTS:
                continue

            cat   = categorise(title, text, source["category_hints"])
            rel   = score(source["weight"], cat)
            added = upsert_item(source_name, item_id, title, url, text[:500], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", source_name, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", source_name, e)
        return 0
