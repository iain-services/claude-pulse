"""npm registry ingestion — tracks new @anthropic-ai/claude-code versions."""
import logging
import requests
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)
SOURCE = "npm — @anthropic-ai/claude-code"


def ingest(source: dict) -> int:
    try:
        resp = requests.get(source["url"], timeout=15)
        resp.raise_for_status()
        data = resp.json()

        versions = data.get("versions", {})
        time_map = data.get("time", {})
        latest   = data.get("dist-tags", {}).get("latest", "")
        new = 0

        # Only ingest the 10 most recent versions to avoid backfilling history
        recent_versions = sorted(
            [(v, time_map.get(v, "")) for v in versions if time_map.get(v)],
            key=lambda x: x[1],
            reverse=True,
        )[:10]

        for version, pub in recent_versions:
            title   = f"@anthropic-ai/claude-code v{version} released"
            url     = f"https://www.npmjs.com/package/@anthropic-ai/claude-code/v/{version}"
            body    = f"Version {version} published to npm. Latest stable: {latest}."
            item_id = f"npm-claude-code-{version}"

            cat   = categorise(title, body, source["category_hints"])
            rel   = score(source["weight"], cat)
            # Boost relevance for the latest version
            if version == latest:
                rel = min(1.0, rel + 0.1)

            added = upsert_item(SOURCE, item_id, title, url, body, pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new versions", SOURCE, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", SOURCE, e)
        return 0
