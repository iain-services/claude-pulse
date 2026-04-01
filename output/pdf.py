"""
PDF generation — renders Jinja2 HTML template → PDF via WeasyPrint.
"""
import logging
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

from config.settings import DIGEST_DIR

logger = logging.getLogger(__name__)
TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_pdf(digest: dict, run_date: date) -> Path:
    env      = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))
    template = env.get_template("digest.html")
    html_str = template.render(**digest)

    pdf_path = DIGEST_DIR / f"Claude_Pulse_{run_date.isoformat()}.pdf"
    logger.info("Converting HTML → PDF via WeasyPrint...")
    HTML(string=html_str, base_url=str(TEMPLATE_DIR)).write_pdf(str(pdf_path))
    size_kb = pdf_path.stat().st_size / 1024
    logger.info("PDF saved: %s (%.1f KB)", pdf_path, size_kb)
    return pdf_path
