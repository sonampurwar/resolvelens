"""Customer email from a text template - NO LLM call.

Edit `templates/customer_email.txt` to change the wording. Available placeholders:
  {customer_name} {issue_brief} {issue_summary} {resolution_or_status} {team_name} {company_name}
The optional first line `Subject: ...` becomes the email subject.
Do not use other curly braces in the template.
"""
from __future__ import annotations

import logging

from .config import Settings
from .schemas import ComplaintData, CustomerEmail

logger = logging.getLogger(__name__)

# Used only if templates/customer_email.txt is missing, so a misplaced file never stops the analysis.
DEFAULT_TEMPLATE = """Subject: Update on your complaint regarding {issue_brief}

Dear {customer_name},

Thank you for bringing your concern to our attention.

We have reviewed your complaint regarding {issue_brief}.

Based on the information available in the complaint record, we would like to provide the following update:

- Issue Summary: {issue_summary}
- Resolution/Current Status: {resolution_or_status}

We appreciate your patience and understanding while this matter is being addressed.

Please feel free to contact us if you require any further clarification or assistance.

Best regards,
{team_name}
{company_name}
"""


class _SafeDict(dict):
    def __missing__(self, key):  # unknown placeholder stays visible instead of crashing
        return "{" + key + "}"


def _shorten(text: str, words: int = 14) -> str:
    return " ".join(text.split()[:words]).rstrip(".")


def resolution_or_status(d: ComplaintData) -> str:
    """Built only from extracted facts - nothing is invented."""
    if d.resolution_provided:
        text = f"{d.resolution_provided.rstrip('.')}. Current status: {d.case_status}."
    else:
        text = (f"Your case is currently marked as {d.case_status}. "
                "Our team is reviewing it and will update you shortly.")
    if d.escalation_required == "Yes":
        text += " The case has been escalated for priority handling."
    return text


def render_customer_email(d: ComplaintData, settings: Settings) -> CustomerEmail:
    if settings.template_path.exists():
        raw = settings.template_path.read_text(encoding="utf-8")
    else:
        logger.warning("Email template not found at %s - using the built-in default.", settings.template_path)
        raw = DEFAULT_TEMPLATE
    first, _, rest = raw.partition("\n")
    if first.strip().lower().startswith("subject:"):
        subject_tpl, body_tpl = first.split(":", 1)[1].strip(), rest.lstrip("\n")
    else:
        subject_tpl, body_tpl = "Update on your complaint", raw
    values = _SafeDict(
        customer_name=d.customer_name or "Valued Customer",
        issue_brief=d.issue_brief or _shorten(d.issue_description),
        issue_summary=d.issue_summary or d.issue_description,
        resolution_or_status=resolution_or_status(d),
        team_name=settings.team_name,
        company_name=settings.company_name,
    )
    return CustomerEmail(subject=subject_tpl.format_map(values),
                         body=body_tpl.format_map(values).strip() + "\n")
