"""
Email delivery — sends the daily digest PDF to PULSE_RECIPIENT via Gmail SMTP.
"""
import logging
import smtplib
from datetime import date
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from config.settings import (
    GMAIL_ADDRESS,
    GMAIL_APP_PASSWORD,
    PULSE_RECIPIENT,
    EMAIL_SUBJECT_TEMPLATE,
    RELEVANCE_ACTIONABLE_MIN,
)

logger = logging.getLogger(__name__)

CATEGORY_COLOURS = {
    "version_release":          "#003087",
    "model_release":            "#7b0000",
    "hook_new":                 "#0085CA",
    "hook_change":              "#0085CA",
    "slash_command":            "#2e7d32",
    "mcp_server":               "#6a1b9a",
    "settings_schema":          "#e65100",
    "permissions_change":       "#bf360c",
    "claude_md_best_practice":  "#4527a0",
    "product_announcement":     "#7b0000",
    "bug_fix":                  "#555",
    "community_tip":            "#888",
    "general":                  "#aaa",
}

CATEGORY_LABELS = {
    "version_release":          "Version Release",
    "model_release":            "New Model",
    "hook_new":                 "New Hook",
    "hook_change":              "Hook Change",
    "slash_command":            "Slash Command",
    "mcp_server":               "MCP Server",
    "settings_schema":          "Settings / Config",
    "permissions_change":       "Permissions Change",
    "claude_md_best_practice":  "CLAUDE.md Best Practice",
    "product_announcement":     "Product Announcement",
    "bug_fix":                  "Bug Fix",
    "community_tip":            "Community Tip",
    "general":                  "General",
}


def build_email_body(digest: dict, run_date: date) -> str:
    grouped   = digest.get("grouped", [])
    community = digest.get("community", [])
    n_items   = digest.get("n_items", 0)
    n_action  = digest.get("n_actionable", 0)

    # What's New section
    whats_new_html = ""
    for group in grouped:
        cat    = group["category"]
        label  = CATEGORY_LABELS.get(cat, cat.replace("_", " ").title())
        colour = CATEGORY_COLOURS.get(cat, "#888")
        items_html = ""
        for item in group["entries"]:
            title = item["title"]
            url   = item.get("url", "")
            src   = item.get("source", "")
            link  = f'<a href="{url}" style="color:{colour}; text-decoration:none;">{title}</a>' if url else title
            items_html += (
                f'<div style="padding:6px 0; border-bottom:1px solid #eef1f7;">'
                f'<p style="margin:0; font-size:12.5px; line-height:1.5; color:#1a1a2e;">{link}</p>'
                f'<p style="margin:2px 0 0; font-size:10.5px; color:#aaa;">{src}</p>'
                f'</div>'
            )
        whats_new_html += (
            f'<div style="margin-bottom:16px;">'
            f'<p style="margin:0 0 6px; font-size:10.5px; font-weight:bold; color:{colour}; '
            f'text-transform:uppercase; letter-spacing:0.07em;">{label}</p>'
            f'<div style="border-left:3px solid {colour}; padding-left:10px;">{items_html}</div>'
            f'</div>'
        )

    if not whats_new_html:
        whats_new_html = '<p style="font-size:12.5px; color:#aaa;">No high-relevance items this week.</p>'

    # Community picks
    community_html = ""
    if community:
        for item in community[:8]:
            title = item["title"]
            url   = item.get("url", "")
            src   = item.get("source", "")
            link  = f'<a href="{url}" style="color:#555; text-decoration:none;">{title}</a>' if url else title
            community_html += (
                f'<p style="margin:4px 0; font-size:12px; color:#555;">'
                f'&bull; {link} <span style="color:#aaa;">— {src}</span></p>'
            )

    return f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1a1a2e; max-width: 640px; margin: 0 auto;">

      <div style="border-top: 4px solid #003087; padding-top: 14px;">
        <p style="font-size:11px; font-weight:bold; color:#1a1a2e; text-transform:uppercase;
                  letter-spacing:0.06em; margin:0 0 2px;">Claude Pulse</p>
        <p style="font-size:11px; color:#555; margin:0 0 6px;">
          Anthropic &amp; Claude Code Intelligence — Weekly Digest
        </p>
        <p style="font-size:10px; color:#8496AF; text-transform:uppercase;
                  letter-spacing:0.07em; margin:0 0 12px;">
          Prepared for Justin Grima
        </p>
        <h2 style="color:#003087; font-size:20px; margin:8px 0;">
          Weekly Digest
        </h2>
        <p style="color:#8496AF; font-size:14px; margin:0;">
          Week of {digest.get("week_label", run_date.strftime("%-d %B %Y"))}
        </p>
      </div>

      <div style="background:#f0f6fb; border-left:4px solid #003087;
                  padding:12px 16px; margin:16px 0; border-radius:2px;">
        <p style="font-size:13px; margin:0;">
          <strong>{n_items}</strong> updates ingested &nbsp;|&nbsp;
          <strong>{n_action}</strong> actionable items
        </p>
      </div>

      <p style="font-size:12px; font-weight:bold; color:#003087; text-transform:uppercase;
                letter-spacing:0.05em; margin:20px 0 10px;">What's New</p>
      {whats_new_html}

      {'<p style="font-size:12px; font-weight:bold; color:#888; text-transform:uppercase; letter-spacing:0.05em; margin:20px 0 8px;">Community Picks</p>' + community_html if community_html else ''}

      <hr style="border:none; border-top:1px solid #c5d5e8; margin:20px 0;">

      <p style="font-size:10px; color:#888;">
        Claude Pulse — weekly Anthropic &amp; Claude Code intelligence.
        Full digest in the attached PDF.
      </p>
      <p style="font-size:10px; color:#aaa; margin-top:6px;">
        &copy; {run_date.year} Justin Grima. All rights reserved.
      </p>

    </body>
    </html>
    """


def send_digest(pdf_path: Path, digest: dict, run_date: date, test_recipient: str = None) -> dict:
    recipient = test_recipient or PULSE_RECIPIENT
    if not recipient:
        logger.error("No recipient configured — set PULSE_RECIPIENT in .env")
        return {"sent": 0, "error": "no recipient"}

    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        logger.error("Gmail credentials not configured — set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env")
        return {"sent": 0, "error": "credentials not set"}

    subject = EMAIL_SUBJECT_TEMPLATE.format(
        date=digest.get("week_label", run_date.strftime("%-d %b %Y")),
        n_items=digest["n_items"],
        n_actionable=digest["n_actionable"],
    )

    html_body = build_email_body(digest, run_date)

    with open(pdf_path, "rb") as f:
        pdf_data = f.read()

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            msg = MIMEMultipart("mixed")
            msg["From"] = f"Claude Pulse <{GMAIL_ADDRESS}>"
            msg["To"]   = recipient
            msg["Subject"] = subject

            alt = MIMEMultipart("alternative")
            alt.attach(MIMEText("Please view this email in an HTML-capable client.", "plain"))
            alt.attach(MIMEText(html_body, "html"))
            msg.attach(alt)

            attachment = MIMEBase("application", "pdf")
            attachment.set_payload(pdf_data)
            encoders.encode_base64(attachment)
            attachment.add_header("Content-Disposition", "attachment", filename=pdf_path.name)
            msg.attach(attachment)

            server.sendmail(GMAIL_ADDRESS, recipient, msg.as_string())
            logger.info("✓ Digest sent to %s", recipient)
            return {"sent": 1, "recipient": recipient}

    except smtplib.SMTPAuthenticationError:
        logger.error("Gmail authentication failed — check credentials in .env")
        return {"sent": 0, "error": "auth_failed"}
    except Exception as e:
        logger.error("Send failed: %s", e)
        return {"sent": 0, "error": str(e)}
