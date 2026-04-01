# Claude Pulse — CLAUDE.md

## What It Is
Comprehensive weekly monitor for Anthropic/Claude Code updates. Ingests 16 sources (official + social + skills discovery), detects cross-platform trends across the full week, generates personalised CLAUDE.md and settings.json update proposals based on your actual config, and emails a Monday morning PDF digest. Never auto-applies anything.

## Current Status
**FULLY LIVE** as of 1 Apr 2026. LaunchAgent installed — fires Monday 7am.
- 16 sources active (official, HN, Reddit ×5, YouTube, Bluesky, GitHub skills discovery)
- Recommendations engine live — reads ~/.claude/ settings + all project CLAUDE.mds
- Cross-platform convergence detection live (bug-fixed 1 Apr 2026 — was silently broken)
- Version collapsing live — patch releases shown as range summary in digest
- Skills discovery quality filter live — MIN_STARS=20, relevance check added
- Approval workflow live (approve/dismiss/applied via manage.py)
- Reuses QLD Middle East Monitor venv (no separate install needed)
- Email recipient: iain.services0@gmail.com

## File Map
```
run.py                         — Main orchestrator (9-step pipeline)
manage.py                      — CLI: status, list-items, list-pending, approve, dismiss, applied, reset-db
config/
  settings.py                  — Paths, thresholds, email config
  sources.py                   — All 16 source definitions
data/
  db.py                        — SQLite schema + init + purge (items, recommendations, config_snapshots, digests)
  digests/                     — Generated PDFs stored here
ingestion/
  anthropic_blog.py            — Anthropic blog RSS
  github_releases.py           — Claude Code GitHub Releases API
  github_discussions.py        — GitHub Issues API (discussions endpoint deprecated)
  hackernews.py                — HN Algolia API
  reddit.py                    — Reddit RSS (r/ClaudeAI, r/LocalLLaMA)
  npm_registry.py              — npm @anthropic-ai/claude-code version tracking
  docs_changelog.py            — Anthropic docs changelog scrape
  social.py                    — YouTube RSS (Anthropic), Bluesky public API, Reddit ×3
  skills_discovery.py          — GitHub search: new claude-code skill/plugin repos
classification/
  categoriser.py               — Tags items by category (13 categories incl. skill_discovered)
  relevance.py                 — Scores 0–1 relevance
  convergence.py               — Cross-platform trending detection (3+ sources = trending)
recommendations/
  config_reader.py             — Reads ~/.claude/settings.json + all project CLAUDE.mds (never writes)
  engine.py                    — Maps items → actionable proposals (idempotent)
output/
  digest.py                    — Assembles context: items + trending + skills + recommendations
  pdf.py                       — WeasyPrint: Jinja2 HTML → PDF
  email.py                     — smtplib: Gmail SMTP send
  templates/digest.html        — Full digest template (cover + action items + trending + what's new + skills + community)
approval/
  workflow.py                  — approve/dismiss/applied state machine
launchagent/
  com.justingrima.claudepulse.plist  — macOS LaunchAgent (7:00am daily)
```

## Key Config Values
- DB: `~/.claude/pulse/pulse.db`
- Logs: `~/.claude/pulse/logs/`
- Digests: `data/digests/`
- Run schedule: Every Monday at 7:00am (LaunchAgent)
- Lookback window: 7 days (168 hours)
- Convergence window: 7 days (trending = same topic across 3+ sources in week)
- Relevance email threshold: 0.4 | Actionable threshold: 0.7
- Item retention: 30 days | Digest retention: 365 days
- Version/model release recs: authoritative sources only (npm, GitHub Releases, Anthropic Blog, Docs)

## Run Commands
```bash
# Uses the QLD Monitor venv — same dependencies
source "/Users/i.a.i.n/projects/QLD Middle East Monitor/.venv/bin/activate"

python run.py                          # Full run (ingest + classify + recs + PDF + email)
python run.py --no-email               # Skip email
python run.py --ingest-only            # Ingest only
python run.py --digest-only            # Regenerate digest from existing DB
python run.py --test-email             # Send to iain.services0@gmail.com only
python run.py --no-recommendations     # Skip recommendation generation

python manage.py status                # DB stats + pending rec count
python manage.py list-items [--hours N]
python manage.py list-pending          # All pending recommendations
python manage.py approve 7             # Print proposal + mark approved
python manage.py dismiss 7             # Dismiss recommendation
python manage.py applied 7             # Mark as applied (after you've done it)
python manage.py reset-db

# Install LaunchAgent (7am daily)
cp launchagent/com.justingrima.claudepulse.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.justingrima.claudepulse.plist
```

## Digest Sections (in order)
1. **Cover** — stat boxes: items, action items, trending, skills
2. **What You Should Do About It** — actionable recs with copy-paste proposals + approve/dismiss commands
3. **Trending Cross-Platform** — items seen across 3+ sources in 24h
4. **What's New** — items grouped by category, colour-coded
5. **New Skills & Plugins** — GitHub-discovered claude-code skill repos
6. **For Your Awareness** — informational recs (no action needed)
7. **Community Picks** — lower-signal HN/Reddit/Bluesky items

## Recommendation Change Types
- `install_update` — run `npm update -g @anthropic-ai/claude-code` (only from authoritative sources)
- `settings_update` — change a field in `~/.claude/settings.json`
- `claude_md_addition` — add a block to your `~/.claude/CLAUDE.md`
- `informational` — no action needed, worth knowing

## Key Technical Decisions
- **Reuses QLD Monitor venv** — no new pip install needed
- **DB at `~/.claude/pulse/pulse.db`** — co-located with Claude config, backed up together
- **Content-hash deduplication** — same item never stored twice
- **Recommendation idempotency** — engine checks existing recs per item before inserting
- **Source gating** — version/model release recs only from npm/GitHub/Anthropic Blog (not HN/Reddit noise)
- **Never auto-applies changes** — all proposals are copy-paste text only
- **LaunchAgent at 7:00am** — staggered 1hr after QLD Monitor (6:00am)

## Known Issues / Planned
- Bluesky public search API returns 403 (auth now required) — fixed, uses bsky.social JWT auth
- GitHub Discussions endpoint deprecated (410) — fixed, falls back to Issues endpoint
- Approval mailto links in email not yet implemented (use manage.py instead)
- Convergence count will be high (~100-180) on first runs due to historical batch; normalises to low tens on subsequent weekly runs
