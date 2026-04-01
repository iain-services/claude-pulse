# Claude Pulse

Weekly intelligence digest for Anthropic and Claude Code updates.

Scrapes 16 sources across official channels, GitHub, Hacker News, Reddit, Bluesky, and YouTube. Detects cross-platform trends, generates personalised improvement proposals for your Claude setup, and emails a PDF digest every Monday morning.

---

## What it does

- **Ingests 16 sources** — Anthropic Blog, Claude Code GitHub Releases, npm registry, Docs changelog, GitHub Issues, HN, Reddit (×5 subreddits), Bluesky, YouTube, and GitHub skills discovery
- **Classifies and scores** each item by category and relevance
- **Detects trends** — flags topics that surface across multiple platform types (official, developer, social) in the same week
- **Generates recommendations** — reads your `~/.claude/settings.json` and all project `CLAUDE.md` files, then proposes specific changes: version updates, settings tweaks, `CLAUDE.md` additions
- **Emails a PDF digest** — structured report covering action items, trending topics, what's new, new skills/plugins, and community picks
- **Never auto-applies anything** — all proposals are copy-paste text; you decide what to act on

---

## Digest sections

1. **Cover** — stat boxes: items ingested, action items, trending topics, new skills
2. **What You Should Do About It** — actionable recommendations with copy-paste proposals
3. **Trending Cross-Platform** — topics seen across 3+ platform types in the week
4. **What's New** — items grouped by category, colour-coded
5. **New Skills & Plugins** — GitHub-discovered claude-code skill repos
6. **For Your Awareness** — informational notes, no action needed
7. **Community Picks** — lower-signal HN/Reddit/Bluesky items

---

## Requirements

- Python 3.11+
- A Gmail account with an [App Password](https://myaccount.google.com/apppasswords) configured
- macOS (for the LaunchAgent scheduler) — Linux works but needs a cron job instead

---

## Setup

**1. Clone and install dependencies**

```bash
git clone https://github.com/YOUR_USERNAME/claude-pulse.git
cd claude-pulse
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Configure credentials**

```bash
cp .env.example .env
# Edit .env with your Gmail address, app password, and recipient email
```

**3. Initialise the database**

```bash
python manage.py status
```

This creates `~/.claude/pulse/pulse.db` on first run.

**4. Test it**

```bash
python run.py --no-email     # Full pipeline, skip sending
python run.py --test-email   # Full pipeline, send to yourself
```

**5. Install the LaunchAgent (macOS — Monday 7am)**

```bash
# Edit the plist first — replace YOUR_USERNAME and YOUR_VENV_PATH
cp launchagent/com.claudepulse.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.claudepulse.plist
```

---

## Run commands

```bash
python run.py                        # Full run (ingest → classify → recs → PDF → email)
python run.py --no-email             # Full run, skip email
python run.py --digest-only          # Rebuild PDF from existing DB only
python run.py --test-email           # Send only to PULSE_RECIPIENT
python run.py --no-recommendations   # Skip recommendation generation

python manage.py status              # DB stats + pending recommendation count
python manage.py list-items          # Recent ingested items
python manage.py list-pending        # All pending recommendations
python manage.py review              # Interactive review (run this after Monday email)
python manage.py approve <id>        # Print proposal + mark approved
python manage.py dismiss <id>        # Dismiss as noise
python manage.py applied <id>        # Mark as applied after you've done it
python manage.py reset-db            # Wipe and reinitialise the database
```

---

## Weekly workflow (5 min)

1. Monday morning — read the PDF digest in your email
2. `python manage.py review` — go through pending recommendations interactively
3. For each actionable rec: copy-paste the proposal, then `python manage.py applied <id>`

---

## Recommendation types

| Type | What it means |
|---|---|
| `install_update` | New Claude Code version — run `npm update -g @anthropic-ai/claude-code` |
| `settings_update` | New field available in `~/.claude/settings.json` |
| `claude_md_addition` | Something worth adding to a `CLAUDE.md` file |
| `informational` | Worth knowing, no action needed |

---

## Sources (16 total)

| Source | Type |
|---|---|
| Anthropic Blog | Official |
| Claude Code GitHub Releases | Official |
| npm @anthropic-ai/claude-code | Official |
| Anthropic Docs Changelog | Official |
| Claude Code GitHub Issues | Developer |
| Hacker News — Claude Code | Social |
| Hacker News — Anthropic | Social |
| Reddit r/ClaudeAI | Social |
| Reddit r/LocalLLaMA | Social |
| Reddit r/MachineLearning | Social |
| Reddit r/artificial | Social |
| Reddit r/ChatGPT | Social |
| Bluesky — Claude/Anthropic | Social |
| YouTube — Anthropic | Social |
| GitHub Skills Discovery | Community |

---

## Configuration

All config lives in `config/settings.py`. Key values:

| Setting | Default | Description |
|---|---|---|
| `DIGEST_LOOKBACK_HOURS` | 168 | Items ingested within this window appear in the digest |
| `CONVERGENCE_HOURS` | 168 | Window for cross-platform trend detection |
| `RELEVANCE_EMAIL_MIN` | 0.4 | Minimum relevance score to include in digest |
| `RELEVANCE_ACTIONABLE_MIN` | 0.7 | Minimum score to appear in action items section |
| `MIN_STARS` | 20 | Minimum GitHub stars for skills discovery |

---

## Project structure

```
run.py                         — Main orchestrator (9-step pipeline)
manage.py                      — CLI management tool
config/
  settings.py                  — Paths, thresholds, email config
  sources.py                   — All source definitions
data/
  db.py                        — SQLite schema and queries
ingestion/                     — One module per source
classification/
  categoriser.py               — Tags items by category
  relevance.py                 — Scores items 0–1
  convergence.py               — Cross-platform trend detection
recommendations/
  config_reader.py             — Reads ~/.claude/ config (never writes)
  engine.py                    — Generates actionable proposals
output/
  digest.py                    — Assembles digest context
  pdf.py                       — Jinja2 HTML → PDF via WeasyPrint
  email.py                     — Gmail SMTP send
  templates/digest.html        — Full digest template
approval/
  workflow.py                  — approve/dismiss/applied state machine
launchagent/
  com.claudepulse.plist        — macOS LaunchAgent template
```

---

## License

MIT
