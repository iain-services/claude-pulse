"""
Social platform ingestion — free, no-API-key sources.

Sources:
  - YouTube: Anthropic channel RSS feed (public, no key)
  - Bluesky: public search API (no auth required)
  - Additional Reddit subreddits: r/MachineLearning, r/artificial, r/ChatGPT
"""
import logging
import feedparser
import requests
from data.db import upsert_item
from classification.categoriser import categorise
from classification.relevance import score

logger = logging.getLogger(__name__)

# Anthropic's YouTube channel ID
ANTHROPIC_YT_CHANNEL_ID = "UCld-pCbVD-8FmVCeMuoYf8Q"
YT_RSS_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={ANTHROPIC_YT_CHANNEL_ID}"

BLUESKY_SEARCH_URL  = "https://bsky.social/xrpc/app.bsky.feed.searchPosts"
BLUESKY_AUTH_URL    = "https://bsky.social/xrpc/com.atproto.server.createSession"
BLUESKY_QUERIES     = ["claude code", "anthropic claude", "claude.ai"]

_bsky_token: str = ""  # module-level cache


def _get_bsky_token() -> str:
    """Authenticate with Bluesky and return a JWT access token. Cached per process."""
    global _bsky_token
    if _bsky_token:
        return _bsky_token

    from config.settings import BSKY_HANDLE, BSKY_APP_PASSWORD
    if not BSKY_HANDLE or not BSKY_APP_PASSWORD:
        return ""

    try:
        resp = requests.post(
            BLUESKY_AUTH_URL,
            json={"identifier": BSKY_HANDLE, "password": BSKY_APP_PASSWORD},
            timeout=15,
        )
        resp.raise_for_status()
        _bsky_token = resp.json().get("accessJwt", "")
        return _bsky_token
    except Exception as e:
        logger.warning("Bluesky auth failed: %s", e)
        return ""

EXTRA_REDDIT_SOURCES = [
    {
        "name": "Reddit r/MachineLearning",
        "url": "https://www.reddit.com/r/MachineLearning/new.rss",
        "weight": 0.4,
        "keyword_filter": ["claude", "anthropic"],
        "category_hints": ["model_release", "community_tip"],
    },
    {
        "name": "Reddit r/artificial",
        "url": "https://www.reddit.com/r/artificial/new.rss",
        "weight": 0.35,
        "keyword_filter": ["claude", "anthropic"],
        "category_hints": ["community_tip", "product_announcement"],
    },
    {
        "name": "Reddit r/ChatGPT",
        "url": "https://www.reddit.com/r/ChatGPT/new.rss",
        "weight": 0.3,
        "keyword_filter": ["claude", "anthropic", "claude code"],
        "category_hints": ["community_tip"],
    },
]


def ingest_youtube(source: dict) -> int:
    """Ingest Anthropic's YouTube channel via public RSS."""
    source_name = source["name"]
    try:
        feed = feedparser.parse(YT_RSS_URL)
        new = 0
        for entry in feed.entries[:20]:
            title   = entry.get("title", "").strip()
            url     = entry.get("link", "")
            summary = entry.get("summary", "") or ""
            pub     = entry.get("published", "") or entry.get("updated", "")
            item_id = entry.get("yt_videoid", url)

            if not title:
                continue

            cat   = categorise(title, summary, source.get("category_hints", []))
            rel   = score(source["weight"], cat)
            added = upsert_item(source_name, item_id, title, url, summary[:500], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", source_name, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", source_name, e)
        return 0


def ingest_bluesky(source: dict) -> int:
    """Search Bluesky API — requires BSKY_HANDLE + BSKY_APP_PASSWORD in .env."""
    source_name = source["name"]
    new = 0
    seen_uris = set()

    token = _get_bsky_token()
    if not token:
        logger.info("%s: skipping — BSKY_HANDLE/BSKY_APP_PASSWORD not set in .env", source_name)
        return 0

    auth_headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }

    for query in BLUESKY_QUERIES:
        try:
            resp = requests.get(
                BLUESKY_SEARCH_URL,
                params={"q": query, "limit": 25, "sort": "top"},
                timeout=15,
                headers=auth_headers,
            )
            resp.raise_for_status()
            posts = resp.json().get("posts", [])

            for post in posts:
                uri   = post.get("uri", "")
                if uri in seen_uris:
                    continue
                seen_uris.add(uri)

                record  = post.get("record", {})
                text    = record.get("text", "").strip()
                if not text:
                    continue

                # Skip very short posts
                if len(text) < 40:
                    continue

                author  = post.get("author", {})
                handle  = author.get("handle", "unknown")
                pub     = record.get("createdAt", "")

                # Construct a readable URL from the AT URI
                # Format: at://did:plc:xxx/app.bsky.feed.post/yyy
                parts = uri.split("/")
                if len(parts) >= 5:
                    did  = parts[2]
                    rkey = parts[-1]
                    url  = f"https://bsky.app/profile/{handle}/post/{rkey}"
                else:
                    url = f"https://bsky.app/search?q={query.replace(' ', '+')}"

                title = text[:100] + ("…" if len(text) > 100 else "")
                item_id = uri

                cat   = categorise(title, text, source.get("category_hints", []))
                rel   = score(source["weight"], cat)
                added = upsert_item(source_name, item_id, title, url, text[:500], pub, cat, rel)
                if added:
                    new += 1

        except Exception as e:
            logger.warning("Bluesky query '%s' failed: %s", query, e)

    logger.info("%s: %d new items", source_name, new)
    return new


def ingest_reddit_extra(source: dict) -> int:
    """Ingest additional Reddit subreddits with keyword filtering."""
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

            if kw_filter:
                combined = (title + " " + summary).lower()
                if not any(kw in combined for kw in kw_filter):
                    continue

            cat   = categorise(title, summary, source.get("category_hints", []))
            rel   = score(source["weight"], cat)
            added = upsert_item(source_name, item_id, title, url, summary[:500], pub, cat, rel)
            if added:
                new += 1

        logger.info("%s: %d new items", source_name, new)
        return new
    except Exception as e:
        logger.warning("%s ingestion failed: %s", source_name, e)
        return 0


def ingest(source: dict) -> int:
    """Route to correct sub-ingestor based on source type."""
    stype = source.get("type", "")
    if stype == "youtube_rss":
        return ingest_youtube(source)
    elif stype == "bluesky_api":
        return ingest_bluesky(source)
    elif stype == "rss":
        return ingest_reddit_extra(source)
    logger.warning("social.ingest: unknown type '%s' for %s", stype, source["name"])
    return 0
