"""Pydantic schemas = the contract for every LLM output."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

YesNo = Literal["Yes", "No"]

ComplaintCategory = Literal[
    "Billing", "Product Defect", "Delivery", "Service Quality",
    "Technical Issue", "Refund", "Other", "Not Applicable",
]

CaseStatus = Literal["Open", "In Progress", "Resolved", "Escalated", "Closed", "Not a Complaint"]


class ComplaintData(BaseModel):
    """Everything extracted from one document in a SINGLE LLM call.

    The customer email (template) and the consolidated report are built from this object.
    """

    customer_name: Optional[str] = Field(None, description="Full name of the customer, null if absent.")
    email: Optional[str] = Field(None, description="Customer email address, null if absent.")
    phone_number: Optional[str] = Field(None, description="Customer phone number, null if absent.")
    complaint_category: ComplaintCategory = Field(description="Best-fit category of the complaint.")
    issue_description: str = Field(description="Short factual description of the issue, only from the document.")
    resolution_provided: Optional[str] = Field(None, description="Resolution already given, null if none.")
    is_complaint: YesNo = Field(description="Yes if the document is a customer complaint.")
    escalation_required: YesNo = Field(description="Yes if escalation is required or already happened.")
    supporting_document_available: YesNo = Field(description="Yes if receipts, photos, invoices etc. are mentioned/attached.")
    case_status: CaseStatus = Field(description="Overall status of the case.")
    issue_summary: Optional[str] = Field(None, description="1-2 sentence summary of the customer's concern; null if not a complaint.")
    issue_brief: Optional[str] = Field(None, description="Short phrase (max 12 words) completing 'regarding ...'; null if not a complaint.")


class CustomerEmail(BaseModel):
    subject: str = Field(description="Email subject line.")
    body: str = Field(description="Full email body including greeting and sign-off.")


class CaseSummary(BaseModel):
    """Internal management summary (second, small LLM call)."""

    case_overview: str
    key_issue: str
    action_taken: str
    current_status: str
    recommended_next_action: str


class ProcessingResult(BaseModel):
    file_name: str
    status: Literal["Success", "Failed"]
    error: Optional[str] = None
    data: Optional[ComplaintData] = None
    email: Optional[CustomerEmail] = None
    email_mode: Optional[str] = None  # "template" or "llm"
    summary: Optional[CaseSummary] = None
    duration_sec: float = 0.0
