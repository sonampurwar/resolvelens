"""Send the generated customer emails via SMTP.

Safe by default:
  * If SMTP is not configured in .env, sending is SIMULATED (nothing leaves your machine).
  * If TEST_RECIPIENT is set, every email is redirected to that address - use it while testing
    so the sample customers never receive anything.
"""
from __future__ import annotations

import csv
import logging
import os
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Tuple

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def _cfg() -> dict:
    return {
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "sender": os.getenv("SMTP_FROM", "") or os.getenv("SMTP_USER", ""),
        "test_to": os.getenv("TEST_RECIPIENT", "").strip(),
    }


def smtp_configured() -> bool:
    c = _cfg()
    return bool(c["host"] and c["user"] and c["password"])


def test_recipient() -> str:
    return _cfg()["test_to"]


def _log_sent(log_file: Path, to: str, subject: str, mode: str) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    new = not log_file.exists()
    with log_file.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["timestamp", "to", "subject", "mode"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), to, subject, mode])


def send_email(to: str, subject: str, body: str, log_file: Path) -> Tuple[bool, str]:
    """Return (ok, info). info is 'sent', 'simulated' or an error message."""
    c = _cfg()
    real_to = c["test_to"] or to
    if not real_to:
        return False, "No recipient email address"
    if not smtp_configured():
        logger.info("SIMULATED email to %s: %s", real_to, subject)
        _log_sent(log_file, real_to, subject, "simulated")
        return True, "simulated"

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = c["sender"], real_to, subject
    msg.set_content(body)
    try:
        if c["port"] == 465:
            with smtplib.SMTP_SSL(c["host"], c["port"], context=ssl.create_default_context(), timeout=20) as s:
                s.login(c["user"], c["password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(c["host"], c["port"], timeout=20) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(c["user"], c["password"])
                s.send_message(msg)
    except Exception as exc:
        logger.error("Email to %s failed: %s", real_to, exc)
        return False, str(exc)
    logger.info("Email sent to %s: %s", real_to, subject)
    _log_sent(log_file, real_to, subject, "sent")
    return True, "sent"
