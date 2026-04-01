"""Anthropic docs changelog scraper."""
import logging
import hashlib
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)
SOURCE = "Anthropic Docs Changelog"
URL = "https://docs.anthropic.com/en/changelog"


def ingest(source: dict) -> int:
    try:
        resp = requests.get(URL, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Each changelog entry is typically an h2/h3 with a date + description
        entries = soup.find_all(["h2", "h3"])
        new = 0

        for tag in entries[:20]:
            title = tag.get_text(strip=True)
            if not title or len(title) < 5:
                continue

            # Grab the sibling paragraph as description
            sibling = tag.find_next_sibling(["p", "ul", "div"])
            body = sibling.get_text(strip=True)[:500] if sibling else ""

            item_id = hashlib.sha256(title.encode()).hexdigest()[:12]
            pub     = datetime.now().strftime("%Y-%m-%d")

            cat   = categorise(title, body, source["category_hints"])
            rel   = score(0.8, cat)
            added = upsert_item(SOURCE, item_id, title, URL, body, pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", SOURCE, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", SOURCE, e)
        return 0
