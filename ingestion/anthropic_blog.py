"""Anthropic blog RSS ingestion."""
import logging
import feedparser
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)
SOURCE = "Anthropic Blog"


def ingest(source: dict) -> int:
    try:
        feed = feedparser.parse(source["url"])
        new = 0
        for entry in feed.entries:
            title   = entry.get("title", "").strip()
            url     = entry.get("link", "")
            summary = entry.get("summary", "") or entry.get("description", "")
            pub     = entry.get("published", "") or entry.get("updated", "")
            item_id = entry.get("id", url)

            if not title:
                continue

            cat   = categorise(title, summary, source["category_hints"])
            rel   = score(source["weight"], cat)
            added = upsert_item(SOURCE, item_id, title, url, summary, pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", SOURCE, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", SOURCE, e)
        return 0
