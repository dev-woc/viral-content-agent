"""Email digest: render the report payload (Jinja2) and send via stdlib smtplib."""

import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

log = logging.getLogger(__name__)
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))


def _smtp_config() -> dict | None:
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        return None
    return {
        "host": host,
        "port": int(os.environ.get("SMTP_PORT") or 587),
        "user": os.environ.get("SMTP_USER") or None,
        "password": os.environ.get("SMTP_PASSWORD") or None,
        "from": os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or "reports@localhost",
        "tls": os.environ.get("SMTP_USE_TLS", "true").strip().lower() not in {"0", "false", "no", "off"},
    }


def render_digest(report: dict, payload: dict) -> str:
    return _env.get_template("digest.html").render(report=report, p=payload)


def render_text(report: dict, payload: dict) -> str:
    lines = [f"{report['name']} - {payload.get('generated_at', '')}", "", payload.get("exec_summary", ""), "", "TOP CLIPS"]
    for t in payload.get("top_clips", []):
        c = t["clip"]
        lines.append(
            f"{t['rank']}. {c['caption'][:60] or c['id']} [{c['platform']}] "
            f"{c['views']:,} views, score {t['virality_score']:.2f} - {c['url']}"
        )
        dna = t.get("dna")
        if dna:
            lines.append(
                f"   hook: {dna['hook']['type']} | format: {dna['format']['type']} | pacing: {dna['format']['pacing']}"
            )
    lines += ["", "PATTERNS"] + [f"- {p.get('pattern') or p.get('name') or p}" for p in payload.get("patterns", [])]
    d = payload.get("pattern_delta", {})
    lines += ["", "CHANGES VS LAST REPORT"]
    for k in ("new", "dropped", "rising", "falling"):
        lines.append(f"{k}: " + (", ".join(str(p.get('pattern') or p.get('name') or p) for p in d.get(k, [])) or "none"))
    return "\n".join(lines)


def build_message(report: dict, payload: dict, cfg: dict, recipients: list[str]) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"[Viral Content Agent] {report['name']}"
    msg["From"] = formataddr(("Viral Content Agent", cfg["from"])) if "<" not in cfg["from"] else cfg["from"]
    msg["To"] = ", ".join(recipients)
    msg.set_content(render_text(report, payload))
    msg.add_alternative(render_digest(report, payload), subtype="html")
    return msg


def send_digest(report: dict, payload: dict) -> tuple[str, str | None]:
    """Send the digest. Returns ``(status, error)`` with status sent | skipped | failed."""
    recipients = (report.get("delivery") or {}).get("email") or []
    if not recipients:
        return "skipped", None
    cfg = _smtp_config()
    if cfg is None:
        log.warning("SMTP not configured (SMTP_HOST unset); skipping digest for report %s", report.get("id"))
        return "skipped", "smtp not configured"
    try:
        msg = build_message(report, payload, cfg, recipients)
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=30) as smtp:
            if cfg["tls"]:
                smtp.starttls()
            if cfg["user"]:
                smtp.login(cfg["user"], cfg["password"] or "")
            smtp.send_message(msg)
    except Exception as e:
        log.exception("failed to send digest for report %s", report.get("id"))
        return "failed", f"{type(e).__name__}: {e}"
    return "sent", None


async def send_digest_async(report: dict, payload: dict) -> tuple[str, str | None]:
    return await asyncio.to_thread(send_digest, report, payload)
