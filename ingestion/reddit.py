"""Reddit RSS ingestion with optional keyword filter."""
import logging
import feedparser
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)


def ingest(source: dict) -> int:
    source_name = source["name"]
    kw_filter = [k.lower() for k in source.get("keyword_filter", [])]
    try:
        feed = feedparser.parse(source["url"])
        new = 0
        for entry in feed.entries:
            title   = entry.get("title", "").strip()
            url     = entry.get("link", "")
            summary = entry.get("summary", "") or ""
            pub     = entry.get("published", "") or entry.get("updated", "")
            item_id = entry.get("id", url)

            if not title:
                continue

            # Apply keyword filter if set (e.g. r/LocalLLaMA — Claude only)
            if kw_filter:
                combined = (title + " " + summary).lower()
                if not any(kw in combined for kw in kw_filter):
                    continue

            cat   = categorise(title, summary, source["category_hints"])
            rel   = score(source["weight"], cat)
            added = upsert_item(source_name, item_id, title, url, summary[:500], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", source_name, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", source_name, e)
        return 0
