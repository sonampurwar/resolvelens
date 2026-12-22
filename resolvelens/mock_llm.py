"""Offline, rule-based stand-in for an LLM (demo mode, no API key).

It only understands the labelled sample documents ("Customer Name: ...").
Use a real provider for free-form documents.
"""
from __future__ import annotations

import re
from typing import Optional

from .llm import BaseLLM
from .schemas import CaseSummary, ComplaintData, CustomerEmail


def _field(text: str, label: str) -> Optional[str]:
    m = re.search(rf"^{label}\s*:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
    if not m:
        return None
    value = m.group(1).strip()
    return None if value.lower() in {"", "n/a", "none", "none yet", "not provided"} else value


def _yes_no(value: Optional[str]) -> str:
    return "Yes" if value and value.strip().lower().startswith(("yes", "y")) else "No"


def _brief_for(category: str, product: Optional[str]) -> str:
    return f"your {category.lower()} issue" + (f" with {product}" if product else "")


class MockLLM(BaseLLM):
    def extract(self, document: str) -> ComplaintData:
        is_complaint = _yes_no(_field(document, "Complaint"))
        resolution = _field(document, "Resolution")
        escalation = _yes_no(_field(document, "Escalation"))
        status_raw = (_field(document, "Status") or "").title()
        valid = {"Open", "In Progress", "Resolved", "Escalated", "Closed"}
        if is_complaint == "No":
            status = "Not a Complaint"
        elif status_raw in valid:
            status = status_raw
        else:
            status = "Escalated" if escalation == "Yes" else ("Resolved" if resolution else "Open")
        category = _field(document, "Category") or "Other"
        allowed = {"Billing", "Product Defect", "Delivery", "Service Quality",
                   "Technical Issue", "Refund", "Other"}
        category = category if category in allowed else "Other"
        issue = _field(document, "Issue") or "Not specified in document."
        return ComplaintData(
            customer_name=_field(document, "Customer Name"),
            email=_field(document, "Email"),
            phone_number=_field(document, "Phone"),
            complaint_category=category if is_complaint == "Yes" else "Not Applicable",
            issue_description=issue,
            resolution_provided=resolution,
            is_complaint=is_complaint,
            escalation_required=escalation,
            supporting_document_available=_yes_no(_field(document, "Supporting Documents")),
            case_status=status,
            issue_summary=issue if is_complaint == "Yes" else None,
            issue_brief=_brief_for(category, _field(document, "Product/Service")) if is_complaint == "Yes" else None,
        )

    def write_summary(self, data: ComplaintData) -> CaseSummary:
        who = data.customer_name or "An unidentified customer"
        if data.case_status in ("Resolved", "Closed"):
            nxt = "Confirm customer satisfaction and close the case."
        elif data.escalation_required == "Yes":
            nxt = "Follow up with the escalation owner and update the customer within 2 business days."
        elif data.is_complaint == "No":
            nxt = "No action required; share the feedback with the relevant team."
        else:
            nxt = "Assign an agent to investigate and contact the customer."
        return CaseSummary(
            case_overview=f"{who} raised a {data.complaint_category} case.",
            key_issue=data.issue_summary or data.issue_description,
            action_taken=data.resolution_provided or "No action recorded yet.",
            current_status=data.case_status,
            recommended_next_action=nxt,
        )

    def write_email(self, data: ComplaintData) -> CustomerEmail:
        name = data.customer_name or "Valued Customer"
        resolution = data.resolution_provided or "Our team is reviewing your case and will follow up shortly."
        body = (f"Dear {name},\n\nThank you for contacting us. We understand your concern: "
                f"{data.issue_summary or data.issue_description}\n\n{resolution}\n\n"
                f"Best regards,\nCustomer Support Team")
        return CustomerEmail(subject="Update on your complaint", body=body)
