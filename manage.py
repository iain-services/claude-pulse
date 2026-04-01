"""
Claude Pulse — management CLI.

Usage:
  python manage.py status
  python manage.py list-items [--hours N]
  python manage.py list-pending
  python manage.py review               ← interactive session: walk through actionable recs
  python manage.py approve <id>
  python manage.py dismiss <id>
  python manage.py applied <id>
  python manage.py reset-db
"""
import argparse
import sys


def cmd_status():
    from data.db import get_status
    s = get_status()
    print()
    print("Claude Pulse — Status")
    print("─" * 50)
    print(f"DB path:                {s['db_path']}")
    print(f"Total items:            {s['total_items']}")
    print(f"Total digests:          {s['total_digests']}")
    print(f"Pending recommendations:{s['pending_recommendations']}")
    print(f"Last digest:            {s['last_digest']}")
    print()
    if s["pending_recommendations"] > 0:
        print(f"  {s['pending_recommendations']} recommendation(s) awaiting your review.")
        print("  Run: python manage.py list-pending")
    print()


def cmd_list_items(hours: int = 48):
    from data.db import get_recent_items
    try:
        from tabulate import tabulate
        use_tabulate = True
    except ImportError:
        use_tabulate = False

    items = get_recent_items(hours=hours, min_relevance=0.0)
    if not items:
        print(f"No items in the last {hours} hours.")
        return

    rows = [
        [
            i["id"],
            i["source"][:22],
            i["category"],
            f"{i['relevance_score']:.2f}",
            "T" if i.get("trending") else "",
            i["title"][:55],
        ]
        for i in items
    ]
    print(f"\nItems from last {hours} hours ({len(items)} total):\n")
    if use_tabulate:
        print(tabulate(rows, headers=["ID", "Source", "Category", "Rel.", "Trend", "Title"]))
    else:
        print(f"{'ID':<5} {'Source':<22} {'Category':<28} {'Rel.':<6} {'Trend':<6} {'Title'}")
        print("─" * 120)
        for r in rows:
            print(f"{r[0]:<5} {r[1]:<22} {r[2]:<28} {r[3]:<6} {r[4]:<6} {r[5]}")
    print()


def cmd_list_pending():
    from data.db import get_pending_recommendations
    recs = get_pending_recommendations()
    if not recs:
        print("\nNo pending recommendations. You're up to date.\n")
        return

    print(f"\nPending recommendations ({len(recs)}):")
    print("─" * 70)
    for rec in recs:
        source_str = f" [{rec.get('item_source', '')}]" if rec.get("item_source") else ""
        print(f"\n  #{rec['id']}  [{rec['change_type']}]{source_str}")
        print(f"  {rec['summary']}")
        if rec.get("target_file"):
            print(f"  Target: {rec['target_file']}")
        print(f"  → python manage.py approve {rec['id']}  |  python manage.py dismiss {rec['id']}")
    print()


def cmd_review():
    """
    Interactive review session — walks through pending actionable recommendations,
    shows each one clearly, and prints a formatted block ready for Claude Code to
    implement. Designed to be run inside a Claude Code session.
    """
    from data.db import get_pending_recommendations, update_recommendation_status

    all_recs = get_pending_recommendations()

    # Focus on the ones worth acting on — claude_md and settings first, then skills, then installs
    priority_order = ["claude_md_addition", "settings_update", "install_update", "informational"]
    actionable = [r for r in all_recs if r["change_type"] in ("claude_md_addition", "settings_update", "install_update")]
    skills     = [r for r in all_recs if r["category"] == "skill_discovered"]

    if not actionable and not skills:
        print("\nNo actionable recommendations pending. You're up to date.\n")
        return

    print()
    print("═" * 65)
    print("  Claude Pulse — Weekly Review Session")
    print("═" * 65)
    print(f"  {len(actionable)} actionable updates  |  {len(skills)} new skills/plugins")
    print("  Review each item below with Claude Code to implement.\n")

    # ── Section 1: CLAUDE.md additions ───────────────────────────────
    md_recs = [r for r in actionable if r["change_type"] == "claude_md_addition"]
    if md_recs:
        print("─" * 65)
        print(f"  CLAUDE.md ADDITIONS ({len(md_recs)} items)")
        print("  These improve how Claude understands your setup.\n")
        for rec in md_recs:
            print(f"  ┌─ #{rec['id']} — {rec['category'].replace('_', ' ').upper()}")
            print(f"  │  {rec['summary']}")
            if rec.get("item_source"):
                print(f"  │  Source: {rec['item_source']}")
            if rec.get("item_url"):
                print(f"  │  Link:   {rec['item_url']}")
            print(f"  │  Target: {rec.get('target_file', '~/.claude/CLAUDE.md')}")
            print("  │")
            print("  │  PROPOSED TEXT:")
            for line in (rec.get("proposal_text") or "").split("\n"):
                print(f"  │    {line}")
            print(f"  └─ Approve: python manage.py approve {rec['id']}  |  Dismiss: python manage.py dismiss {rec['id']}")
            print()

    # ── Section 2: Settings updates ──────────────────────────────────
    settings_recs = [r for r in actionable if r["change_type"] == "settings_update"]
    if settings_recs:
        print("─" * 65)
        print(f"  SETTINGS.JSON UPDATES ({len(settings_recs)} items)\n")
        for rec in settings_recs:
            print(f"  ┌─ #{rec['id']} — {rec['summary']}")
            if rec.get("item_url"):
                print(f"  │  Link: {rec['item_url']}")
            print("  │  PROPOSED CHANGE:")
            for line in (rec.get("proposal_text") or "").split("\n"):
                print(f"  │    {line}")
            print(f"  └─ Approve: python manage.py approve {rec['id']}  |  Dismiss: python manage.py dismiss {rec['id']}")
            print()

    # ── Section 3: Install updates ───────────────────────────────────
    install_recs = [r for r in actionable if r["change_type"] == "install_update"]
    if install_recs:
        # Deduplicate — only show one install_update rec (they all say the same thing)
        seen = set()
        print("─" * 65)
        print("  INSTALL UPDATES\n")
        for rec in install_recs:
            cmd = rec.get("proposal_text", "")
            if cmd in seen:
                update_recommendation_status(rec["id"], "dismissed")
                continue
            seen.add(cmd)
            print(f"  ┌─ #{rec['id']} — {rec['summary']}")
            print(f"  │  Run: {cmd}")
            print(f"  └─ Approve: python manage.py approve {rec['id']}  |  Dismiss: python manage.py dismiss {rec['id']}")
            print()

    # ── Section 4: New skills ────────────────────────────────────────
    if skills:
        print("─" * 65)
        print(f"  NEW SKILLS & PLUGINS ({len(skills)} discovered this week)\n")
        for rec in skills[:15]:
            title = rec.get("item_title", rec.get("summary", ""))
            url   = rec.get("item_url", "")
            desc  = (rec.get("proposal_text") or "").split("\n")[1] if rec.get("proposal_text") else ""
            print(f"  • #{rec['id']}  {title}")
            if desc:
                print(f"       {desc.strip()}")
            if url:
                print(f"       {url}")
            print()

    print("═" * 65)
    print("  To implement: share this output with Claude Code.")
    print("  Claude will read each proposal and edit your CLAUDE.md files.")
    print("═" * 65)
    print()


def cmd_approve(rec_id: int):
    from approval.workflow import approve
    approve(rec_id)


def cmd_dismiss(rec_id: int):
    from approval.workflow import dismiss
    dismiss(rec_id)


def cmd_applied(rec_id: int):
    from approval.workflow import mark_applied
    mark_applied(rec_id)


def cmd_reset_db():
    confirm = input("This will wipe all data. Type 'yes' to confirm: ").strip()
    if confirm != "yes":
        print("Aborted.")
        return
    from config.settings import DB_PATH
    if DB_PATH.exists():
        DB_PATH.unlink()
        print(f"Deleted {DB_PATH}")
    from data.db import init_db
    init_db()
    print("Database reset and reinitialised.")


def main():
    p = argparse.ArgumentParser(description="Claude Pulse management CLI")
    sub = p.add_subparsers(dest="command")

    sub.add_parser("status",       help="Show DB stats, pending recommendations, last run info")
    li = sub.add_parser("list-items", help="List recent ingested items")
    li.add_argument("--hours", type=int, default=48, help="Lookback window in hours (default 48)")
    sub.add_parser("list-pending", help="List all pending recommendations")
    sub.add_parser("review",       help="Interactive review session — walk through actionable items")

    ap = sub.add_parser("approve", help="Approve a recommendation (print proposal + mark approved)")
    ap.add_argument("id", type=int, help="Recommendation ID")

    di = sub.add_parser("dismiss", help="Dismiss a recommendation")
    di.add_argument("id", type=int, help="Recommendation ID")

    app = sub.add_parser("applied", help="Mark a recommendation as applied")
    app.add_argument("id", type=int, help="Recommendation ID")

    sub.add_parser("reset-db", help="Wipe and reinitialise the database")

    args = p.parse_args()

    if args.command == "status":
        cmd_status()
    elif args.command == "list-items":
        cmd_list_items(hours=args.hours)
    elif args.command == "list-pending":
        cmd_list_pending()
    elif args.command == "review":
        cmd_review()
    elif args.command == "approve":
        cmd_approve(args.id)
    elif args.command == "dismiss":
        cmd_dismiss(args.id)
    elif args.command == "applied":
        cmd_applied(args.id)
    elif args.command == "reset-db":
        cmd_reset_db()
    else:
        p.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
