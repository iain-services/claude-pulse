"""
Claude Pulse — main orchestrator.

Pipeline:
  1. Initialise DB
  2. Ingest all sources (official + social + skills discovery)
  3. Convergence detection (mark cross-platform trending items)
  4. Config snapshot (read ~/.claude/ — never writes)
  5. Generate recommendations
  6. Build digest context
  7. Render PDF
  8. Send email
  9. Record + purge old data
"""
import argparse
import logging
import sys
from datetime import date
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)-24s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)


def _add_file_handler(run_date: date):
    from config.settings import LOG_DIR
    log_path = LOG_DIR / f"run_{run_date.isoformat()}.log"
    fh = logging.FileHandler(log_path)
    fh.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)-24s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logging.getLogger().addHandler(fh)


logger = logging.getLogger("run")
DIVIDER = "=" * 60


def parse_args():
    p = argparse.ArgumentParser(description="Claude Pulse — daily Anthropic/Claude Code digest")
    p.add_argument("--no-email",          action="store_true", help="Skip email send")
    p.add_argument("--ingest-only",       action="store_true", help="Ingest only, no digest or email")
    p.add_argument("--digest-only",       action="store_true", help="Regenerate digest from existing DB, no ingestion")
    p.add_argument("--test-email",        action="store_true", help="Send to GMAIL_ADDRESS only (test mode)")
    p.add_argument("--no-recommendations",action="store_true", help="Skip recommendation generation")
    return p.parse_args()


def run_ingestion() -> int:
    from config.sources import SOURCES
    import ingestion.anthropic_blog     as m_blog
    import ingestion.github_releases    as m_gh_rel
    import ingestion.github_discussions as m_gh_disc
    import ingestion.hackernews         as m_hn
    import ingestion.reddit             as m_reddit
    import ingestion.npm_registry       as m_npm
    import ingestion.docs_changelog     as m_docs
    import ingestion.social             as m_social
    import ingestion.skills_discovery   as m_skills

    total_new = 0
    for source in SOURCES:
        name  = source["name"]
        stype = source["type"]
        router = source.get("router", "")

        # Route to correct module
        if stype == "github_search":
            mod = m_skills
        elif stype in ("youtube_rss", "bluesky_api") or router == "social":
            mod = m_social
        elif stype == "rss":
            if "reddit" in name.lower():
                mod = m_reddit
            elif "docs" in name.lower() or "changelog" in name.lower():
                mod = m_docs
            else:
                mod = m_blog
        elif stype == "github_releases":
            mod = m_gh_rel
        elif stype in ("github_discussions", "github_issues"):
            mod = m_gh_disc
        elif stype == "hn_api":
            mod = m_hn
        elif stype == "npm_api":
            mod = m_npm
        else:
            logger.warning("No module for source type '%s' (%s) — skipping", stype, name)
            continue

        new = mod.ingest(source)
        total_new += new

    return total_new


def main():
    args = parse_args()
    run_date = date.today()
    _add_file_handler(run_date)

    logger.info(DIVIDER)
    logger.info("Claude Pulse — Weekly Run: %s", run_date)
    logger.info(DIVIDER)

    # Step 1: Init DB
    logger.info("Step 1: Initialising database...")
    from data.db import init_db
    init_db()

    # Step 2: Ingestion
    if not args.digest_only:
        logger.info("Step 2: Ingesting sources (official + social + skills discovery)...")
        total_new = run_ingestion()
        logger.info("Ingestion complete — %d new items", total_new)
    else:
        logger.info("Step 2: --digest-only mode, skipping ingestion")

    if args.ingest_only:
        logger.info("--ingest-only mode, stopping after ingestion")
        return

    # Step 3: Convergence detection
    logger.info("Step 3: Running cross-platform convergence detection...")
    from classification.convergence import detect_trending
    n_trending = detect_trending(hours=24)
    logger.info("Convergence: %d trending items", n_trending)

    # Step 4: Config snapshot
    if not args.no_recommendations:
        logger.info("Step 4: Reading Claude config snapshot...")
        from recommendations.config_reader import get_full_snapshot
        import json
        snapshot = get_full_snapshot()
        logger.info(
            "Config snapshot: model=%s, hooks=%s, installed_version=%s",
            snapshot.get("current_model", "not set"),
            snapshot.get("configured_hooks", []),
            snapshot.get("installed_version", "unknown"),
        )

        # Save snapshot to DB
        from data.db import save_config_snapshot
        save_config_snapshot(
            settings_json=json.dumps(snapshot["settings"]),
            global_claude_md=snapshot["global_claude_md"][:2000],
            installed_version=snapshot["installed_version"],
            latest_npm_version="",  # will be set after ingestion in a future pass
        )

        # Step 5: Generate recommendations
        logger.info("Step 5: Generating recommendations...")
        from data.db import get_recent_items
        from recommendations.engine import generate_recommendations
        from config.settings import RELEVANCE_EMAIL_MIN
        recent_items = get_recent_items(hours=48, min_relevance=RELEVANCE_EMAIL_MIN)
        n_recs = generate_recommendations(recent_items, snapshot)
        logger.info("Recommendations: %d new", n_recs)
    else:
        logger.info("Step 4+5: --no-recommendations mode, skipping")

    # Step 6: Build digest
    logger.info("Step 6: Building digest...")
    from output.digest import build_digest
    digest = build_digest(run_date)
    logger.info(
        "Digest: %d items | %d actionable | %d recommendations | %d trending | %d skills",
        digest["n_items"], digest["n_actionable"], digest["n_recommendations"],
        digest["n_trending"], digest["n_skills"],
    )

    # Step 7: Render PDF
    logger.info("Step 7: Rendering PDF...")
    from output.pdf import render_pdf
    pdf_path = render_pdf(digest, run_date)

    # Step 8: Send email
    if not args.no_email:
        from config.settings import GMAIL_ADDRESS
        test_recipient = GMAIL_ADDRESS if args.test_email else None
        mode = f"TEST MODE — {test_recipient}" if test_recipient else "sending to recipient"
        logger.info("Step 8: Sending email (%s)...", mode)
        from output.email import send_digest
        result = send_digest(pdf_path, digest, run_date, test_recipient=test_recipient)
        logger.info("Email: %s", result)
    else:
        logger.info("Step 8: --no-email mode, skipping send")

    # Step 9: Record + purge
    logger.info("Step 9: Recording digest + purging old data...")
    from data.db import record_digest, purge_old_data
    record_digest(
        run_date.isoformat(), str(pdf_path),
        digest["n_items"], digest["n_actionable"],
        digest["n_recommendations"],
    )
    purge_old_data()

    logger.info(DIVIDER)
    logger.info("Run complete — %d recommendations pending your review", digest["n_recommendations"])
    if digest["n_recommendations"] > 0:
        logger.info("Review with: python manage.py list-pending")
    logger.info(DIVIDER)


if __name__ == "__main__":
    main()
