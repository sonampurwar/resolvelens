"""Write outputs: JSON, emails, summaries and the consolidated CSV report (all from the same data)."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import List

from .schemas import ProcessingResult

COLUMN_LABELS = {
    "file_name": "Reference Complaint File",
    "processing_status": "Processing Status",
    "customer_name": "Customer Name",
    "email": "Customer Email",
    "phone_number": "Contact Number",
    "complaint_category": "Complaint Category",
    "is_complaint": "Complaint Identified",
    "escalation_required": "Escalation Required",
    "supporting_document_available": "Supporting Documents Available",
    "case_status": "Case Status",
    "issue_description": "Issue Description",
    "issue_summary": "Issue Summary",
    "resolution_provided": "Resolution Provided",
    "email_subject": "Response Email Subject",
    "email_mode": "Email Generation Mode",
    "recommended_next_action": "Recommended Next Action",
    "duration_sec": "Processing Time (sec)",
    "error": "Error Details",
}
CSV_COLUMNS = list(COLUMN_LABELS)


def output_stem(file_name: str) -> str:
    """complaint_001.txt -> complaint_001_txt (keeps .txt and .pdf versions apart)."""
    p = Path(file_name)
    return f"{p.stem}_{p.suffix.lstrip('.')}" if p.suffix else p.stem


def build_rows(results: List[ProcessingResult]) -> List[dict]:
    """One flat dict per processed file (CSV and web UI)."""
    rows = []
    for r in results:
        row = {c: "" for c in CSV_COLUMNS}
        row.update(file_name=r.file_name, processing_status=r.status,
                   duration_sec=r.duration_sec, error=r.error or "")
        if r.data:
            d = r.data
            row.update(
                customer_name=d.customer_name or "", email=d.email or "",
                phone_number=d.phone_number or "", complaint_category=d.complaint_category,
                is_complaint=d.is_complaint, escalation_required=d.escalation_required,
                supporting_document_available=d.supporting_document_available,
                case_status=d.case_status, issue_description=d.issue_description,
                issue_summary=d.issue_summary or "", resolution_provided=d.resolution_provided or "")
        row["email_subject"] = r.email.subject if r.email else ""
        row["email_mode"] = (r.email_mode or "").title()
        row["recommended_next_action"] = r.summary.recommended_next_action if r.summary else ""
        rows.append(row)
    return rows


def labelled_rows(results: List[ProcessingResult]) -> List[dict]:
    return [{COLUMN_LABELS[k]: v for k, v in row.items()} for row in build_rows(results)]


def write_outputs(results: List[ProcessingResult], output_dir: Path) -> Path:
    dirs = {k: output_dir / k for k in ("structured_data", "customer_emails", "case_summaries")}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    for r in results:
        if r.status != "Success":
            continue
        stem = output_stem(r.file_name)
        (dirs["structured_data"] / f"{stem}.json").write_text(r.data.model_dump_json(indent=2), encoding="utf-8")
        if r.email:
            (dirs["customer_emails"] / f"{stem}.txt").write_text(
                f"Subject: {r.email.subject}\n\n{r.email.body}", encoding="utf-8")
        s = r.summary
        (dirs["case_summaries"] / f"{stem}.md").write_text(
            f"# Case Summary - {r.file_name}\n\n"
            f"**Case overview:** {s.case_overview}\n\n"
            f"**Key issue:** {s.key_issue}\n\n"
            f"**Action taken:** {s.action_taken}\n\n"
            f"**Current status:** {s.current_status}\n\n"
            f"**Recommended next action:** {s.recommended_next_action}\n", encoding="utf-8")

    report = output_dir / "final_report.csv"
    with report.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(COLUMN_LABELS.values()))
        writer.writeheader()
        writer.writerows(labelled_rows(results))
    return report
