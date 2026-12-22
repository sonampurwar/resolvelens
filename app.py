"""ResolveLens - single-page Streamlit UI.

Run:  streamlit run app.py
"""
from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from resolvelens.config import SUPPORTED_EXTENSIONS, Settings
from resolvelens.emailer import send_email, smtp_configured, test_recipient
from resolvelens.llm import get_llm
from resolvelens.logger import setup_logging
from resolvelens.uploads import file_hash, save_upload, size_error
from resolvelens.workflow import process_batch
from resolvelens.writers import labelled_rows, output_stem, write_outputs

APP_NAME = "ResolveLens"
PAGE_SIZE = 10
settings = Settings()
setup_logging(settings.log_dir)
st.set_page_config(page_title=f"{APP_NAME} | Complaint Processing", layout="wide")

# ---------------------------------------------------------------- styling
st.markdown(
    """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1400px;}
html, body, [class*="css"] {font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;}

.topbar {display: flex; justify-content: space-between; align-items: center;
         padding: 0.9rem 1.4rem; background: #FFFFFF; border: 1px solid #E2E8F0;
         border-left: 5px solid #1E3A8A; border-radius: 8px; margin-bottom: 0.4rem;}
.brand {font-size: 1.45rem; font-weight: 700; color: #0F172A; letter-spacing: -0.01em;}
.tagline {font-size: 0.85rem; color: #64748B; margin-top: 1px;}
.chip {display: inline-block; font-size: 0.75rem; color: #334155; background: #F1F5F9;
       border: 1px solid #E2E8F0; padding: 3px 10px; border-radius: 6px; margin-left: 0.4rem;}

.sec {display: flex; align-items: baseline; gap: 0.7rem; margin: 2rem 0 0.1rem 0;
      padding-bottom: 0.45rem; border-bottom: 1px solid #E2E8F0;}
.sec-no {font-size: 0.8rem; font-weight: 700; color: #94A3B8; letter-spacing: 0.08em;}
.sec-ttl {font-size: 1.2rem; font-weight: 650; color: #0F172A;}
.sec-cap {color: #64748B; font-size: 0.88rem; margin: 0.4rem 0 0.9rem 0;}

[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px;
                          padding: 0.85rem 1.1rem; box-shadow: 0 1px 2px rgba(15,23,42,.04);}
[data-testid="stMetricLabel"] p {font-size: 0.78rem; color: #64748B; text-transform: uppercase; letter-spacing: .04em;}
[data-testid="stMetricValue"] {font-size: 1.7rem; color: #0F172A;}

div[data-testid="stVerticalBlockBorderWrapper"] {background: #FFFFFF; border-color: #E2E8F0 !important;
                                                  border-radius: 8px !important;}
.col-head {font-size: 0.7rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em;
           color: #64748B; padding: 0.35rem 0 0.15rem 0;}
.cell {font-size: 0.9rem; color: #0F172A;}
.cell-muted {font-size: 0.9rem; color: #64748B;}

.stButton > button, .stDownloadButton > button, [data-testid="stPopover"] > button {
    border-radius: 6px; font-weight: 600; font-size: 0.85rem;}
[data-testid="stSidebar"] {border-right: 1px solid #E2E8F0;}
[data-testid="stSidebar"] h2 {font-size: 1rem; text-transform: uppercase; letter-spacing: .06em; color: #334155;}

.badge {display: inline-block; padding: 2px 10px; border-radius: 6px; font-size: 0.76rem;
        font-weight: 600; border: 1px solid; white-space: nowrap;}
.b-green {background: #ECFDF3; color: #027A48; border-color: #ABEFC6;}
.b-amber {background: #FFFAEB; color: #B54708; border-color: #FEDF89;}
.b-red {background: #FEF3F2; color: #B42318; border-color: #FECDCA;}
.b-blue {background: #EFF8FF; color: #175CD3; border-color: #B2DDFF;}
.b-gray {background: #F2F4F7; color: #344054; border-color: #D0D5DD;}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- state
ss = st.session_state
ss.setdefault("results", None)
ss.setdefault("sent", {})
ss.setdefault("analyzed", set())     # saved file names analyzed successfully
ss.setdefault("saved", {})           # upload id -> name saved in data/
ss.setdefault("orig", {})            # saved name -> original upload name
ss.setdefault("notice", None)       # (kind, message) shown under the Generate button
ss.setdefault("deleted_ids", set())  # upload ids the user deleted (so they are not re-saved)

BADGE_KIND = {
    "Resolved": "green", "Closed": "green", "Success": "green", "Already Analyzed": "green", "Sent": "green",
    "Escalated": "red", "Failed": "red", "Failed - Retry Available": "red",
    "Open": "amber", "Pending Analysis": "amber",
    "In Progress": "blue", "Not a Complaint": "gray", "Not sent": "gray",
}


def badge(text: str) -> str:
    kind = BADGE_KIND.get(text)
    if kind is None:
        low = text.lower()
        kind = ("amber" if low.startswith("simulated") else "red" if low.startswith("failed") else "gray")
    return f'<span class="badge b-{kind}">{escape(text)}</span>'


def cell(col, text, muted: bool = False) -> None:
    col.markdown(f'<div class="{"cell-muted" if muted else "cell"}">{escape(str(text))}</div>',
                 unsafe_allow_html=True)


def section(num: str, title: str, caption: str = "") -> None:
    st.markdown(f'<div class="sec"><span class="sec-no">{num}</span><span class="sec-ttl">{title}</span></div>',
                unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="sec-cap">{caption}</div>', unsafe_allow_html=True)


def head_row(titles: list[str], widths: list[float]) -> None:
    for col, title in zip(st.columns(widths), titles):
        col.markdown(f'<div class="col-head">{title}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- pagination
def _go(key: str, delta: int) -> None:
    ss[key] = ss.get(key, 0) + delta


def page_window(total: int, key: str):
    pages = max(1, -(-total // PAGE_SIZE))
    page = min(max(ss.get(key, 0), 0), pages - 1)
    ss[key] = page
    start = page * PAGE_SIZE
    return start, min(start + PAGE_SIZE, total), page, pages


def page_controls(key: str, page: int, pages: int, total: int) -> None:
    c1, c2, c3 = st.columns([1, 1, 8])
    c1.button("Previous", key=f"{key}_prev", disabled=page == 0, on_click=_go, args=(key, -1))
    c2.button("Next", key=f"{key}_next", disabled=page >= pages - 1, on_click=_go, args=(key, 1))
    c3.caption(f"Page {page + 1} of {pages}   |   {total} record(s)   |   {PAGE_SIZE} per page")


# ---------------------------------------------------------------- actions
def run_pipeline(pending: list[Path]) -> bool:
    """Analyze the pending files. Returns True when results were produced.

    Problems are stored in ss.notice so they stay visible (the page is only reloaded on success).
    """
    ss.notice = None
    try:
        llm = get_llm(settings)
    except Exception as exc:
        ss.notice = ("error", f"Could not start AI provider '{settings.provider}': {exc}")
        return False
    try:
        with st.spinner(f"Analyzing {len(pending)} document(s)..."):
            new_results = process_batch(pending, llm, settings)
    except Exception as exc:
        ss.notice = ("error", f"Analysis failed: {exc}")
        return False

    names = {r.file_name for r in new_results}
    merged = [r for r in (ss.results or []) if r.file_name not in names] + new_results
    merged.sort(key=lambda r: r.file_name)
    for r in new_results:
        if r.status == "Success":
            ss.analyzed.add(r.file_name)
    ss.results = merged
    for k in ("rep_page", "mail_page"):
        ss[k] = 0

    ok = sum(r.status == "Success" for r in new_results)
    bad = len(new_results) - ok
    kind, msg = ("success", f"Analysis complete: {ok} succeeded, {bad} failed.")
    if bad:
        kind = "warning"
        msg += " Open the report below to see the error for each failed document."
    try:
        write_outputs(merged, settings.output_dir)
    except OSError as exc:  # e.g. final_report.csv is open in Excel
        kind = "warning"
        msg += f" Results could not be saved to the output folder ({exc}). Close any open output file and run again."
    ss.notice = (kind, msg)
    return True


def reset_session() -> None:
    ss.results = None
    ss.sent = {}
    ss.analyzed = set()


def send_one(file_name: str) -> None:
    r = next(x for x in ss.results if x.file_name == file_name)
    ok, info = send_email(r.data.email or "", r.email.subject, r.email.body,
                          settings.output_dir / "sent_emails_log.csv")
    if ok:
        label = "Sent" if info == "sent" else "Simulated (SMTP not configured)"
        ss.sent[file_name] = label
        st.toast(f"{label}: {file_name}")
    else:
        ss.sent[file_name] = f"Failed: {info}"
        st.toast(f"Failed: {info}")


def delete_document(name: str) -> None:
    """Remove the file from the data folder, all tables and its generated outputs."""
    try:
        (settings.input_dir / name).unlink(missing_ok=True)
    except OSError as exc:
        st.toast(f"Could not delete {name}: {exc}")
        return
    stem = output_stem(name)
    for sub, ext in (("structured_data", ".json"), ("customer_emails", ".txt"), ("case_summaries", ".md")):
        (settings.output_dir / sub / f"{stem}{ext}").unlink(missing_ok=True)
    for uid, saved_name in list(ss.saved.items()):
        if saved_name == name:
            ss.deleted_ids.add(uid)  # the uploader widget still holds the file; never re-save it
            ss.saved.pop(uid)
    ss.analyzed.discard(name)
    ss.sent.pop(name, None)
    ss.orig.pop(name, None)
    if ss.results is not None:
        remaining = [r for r in ss.results if r.file_name != name]
        ss.results = remaining or None
        if remaining:
            write_outputs(remaining, settings.output_dir)
        else:
            (settings.output_dir / "final_report.csv").unlink(missing_ok=True)
    st.toast(f"Deleted {name}")


def delete_control(col, name: str, tag: str) -> None:
    with col.popover("Delete", use_container_width=True):
        st.markdown(f"Delete **{escape(name)}**?")
        st.caption("This removes the file from the data folder, from every table and deletes its generated outputs.")
        st.button("Confirm delete", key=f"{tag}_del_{name}", type="primary",
                  on_click=delete_document, args=(name,))


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Control Panel")
    providers = ["mock", "openai", "gemini", "ollama"]
    settings.provider = st.selectbox(
        "AI provider", providers,
        index=providers.index(settings.provider if settings.provider in providers else "mock"),
        help="'mock' is an offline demo and needs no API key.")
    modes = ["template", "llm"]
    settings.email_mode = st.selectbox(
        "Customer email generation", modes,
        index=modes.index(settings.email_mode if settings.email_mode in modes else "template"),
        format_func=lambda m: "Template (no AI call)" if m == "template" else "AI generated",
        help="Template fills templates/customer_email.txt from the extracted data. "
             "AI generated asks the model to write the email.")
    st.button("Reset session results", on_click=reset_session, use_container_width=True)
    st.divider()
    st.caption("EMAIL DELIVERY")
    if smtp_configured():
        st.success("SMTP configured: emails are really sent.")
        if test_recipient():
            st.info(f"Test mode: all emails go to {test_recipient()}")
        else:
            st.warning("No TEST_RECIPIENT set: emails go to real customer addresses.")
    else:
        st.info("SMTP not configured: Send only simulates.")
    st.divider()
    with st.expander("Diagnostics"):
        log_file = settings.log_dir / "run.log"
        if log_file.exists():
            st.code("\n".join(log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]),
                    language="text")
        else:
            st.caption("No log yet.")
    st.divider()
    st.caption("UPLOAD RULES")
    st.write(f"Formats: {', '.join(sorted(e.lstrip('.') for e in SUPPORTED_EXTENSIONS))}")
    st.write(f"Maximum size: {settings.max_file_mb} MB per file")
    st.write("Files are stored in the data folder. Duplicate names get a number (_1, _2).")

# ---------------------------------------------------------------- top bar
st.markdown(
    f"""
<div class="topbar">
  <div><div class="brand">{APP_NAME}</div>
       <div class="tagline">AI complaint and case processing</div></div>
  <div><span class="chip">Provider: {escape(settings.provider)}</span>
       <span class="chip">Email: {'Template' if settings.email_mode == 'template' else 'AI generated'}</span></div>
</div>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- 01 intake
section("01", "Document Intake", "Upload complaint documents. Files are stored in the data folder.")
exts = sorted(e.lstrip(".") for e in SUPPORTED_EXTENSIONS)
uploaded = st.file_uploader(f"Upload documents (max {settings.max_file_mb} MB each)", type=exts,
                            accept_multiple_files=True, label_visibility="collapsed")

data_dir = settings.input_dir
valid: dict[str, Path] = {}  # saved name -> path in data/
for f in (uploaded or []):
    problem = size_error(f.name, f.size, settings.max_file_mb)
    if problem:
        st.error(problem)
        continue
    content = f.getvalue()
    uid = getattr(f, "file_id", None) or f"{f.name}|{file_hash(content)}"
    if uid in ss.deleted_ids:
        continue
    saved_name = ss.saved.get(uid)
    if not saved_name or not (data_dir / saved_name).exists():
        saved_name = save_upload(data_dir, f.name, content).name  # adds _1, _2 ... if the name exists
        ss.saved[uid] = saved_name
        ss.orig[saved_name] = f.name
    valid[saved_name] = data_dir / saved_name

file_count = sum(p.exists() for p in valid.values())
failed = {r.file_name for r in (ss.results or []) if r.status == "Failed"}
pending = [p for name, p in valid.items() if name not in ss.analyzed]


def file_status(name: str) -> str:
    if name in ss.analyzed:
        return "Already Analyzed"
    return "Failed - Retry Available" if name in failed else "Pending Analysis"


if file_count:
    names = list(valid)
    start, end, page, pages = page_window(len(names), "files_page")
    widths = [0.5, 2.5, 2.5, 0.9, 1.1, 1.9, 1.0]
    head_row(["No.", "Document Name", "Original File Name", "Format", "Size (KB)", "Analysis Status", "Action"], widths)
    for i, name in enumerate(names[start:end], start + 1):
        with st.container(border=True):
            cols = st.columns(widths, vertical_alignment="center")
            cell(cols[0], i, muted=True)
            cell(cols[1], name)
            cell(cols[2], ss.orig.get(name, name), muted=True)
            cell(cols[3], Path(name).suffix.lstrip(".").upper())
            cell(cols[4], round(valid[name].stat().st_size / 1024, 1))
            cols[5].markdown(badge(file_status(name)), unsafe_allow_html=True)
            delete_control(cols[6], name, "files")
    page_controls("files_page", page, pages, len(names))
    renamed = [(ss.orig.get(n, n), n) for n in valid if ss.orig.get(n, n) != n]
    if renamed:
        st.info("A file with the same name already existed, so a number was added: "
                + "; ".join(f"{a} saved as {b}" for a, b in renamed))
    st.caption(f"{file_count} document(s) in this session, {len(pending)} waiting for analysis.")

can_run = file_count >= 1 and len(pending) >= 1
if file_count < 1:
    st.error("Add at least one file to enable analysis.")
elif not pending:
    st.info("All uploaded files are already analyzed. Upload a new file to run another analysis.")

if st.button("Generate Analysis", type="primary", disabled=not can_run):
    if run_pipeline(pending):
        st.rerun()  # refresh the tables above; the notice is kept in session state

if ss.notice:
    getattr(st, ss.notice[0])(ss.notice[1])

results = ss.results

# ---------------------------------------------------------------- 02 report
if results:
    rows = labelled_rows(results)
    section("02", "Consolidated Report", "One row per analyzed document. Open Details for the full record.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Documents Processed", len(results))
    m2.metric("Complaints Identified", sum(r["Complaint Identified"] == "Yes" for r in rows))
    m3.metric("Escalations", sum(r["Escalation Required"] == "Yes" for r in rows))
    m4.metric("Failed Documents", sum(r.status == "Failed" for r in results))
    st.write("")

    start, end, page, pages = page_window(len(results), "rep_page")
    widths = [0.5, 2.3, 1.8, 1.7, 1.3, 1.3, 1.6, 1.0, 1.0]
    head_row(["No.", "Reference Complaint File", "Customer Name", "Complaint Category", "Complaint",
              "Escalation", "Case Status", "Record", "Action"], widths)
    for i, r in enumerate(results[start:end], start + 1):
        with st.container(border=True):
            cols = st.columns(widths, vertical_alignment="center")
            d = r.data
            cell(cols[0], i, muted=True)
            cell(cols[1], r.file_name)
            cell(cols[2], (d.customer_name if d else None) or "-")
            cell(cols[3], d.complaint_category if d else "-")
            cell(cols[4], d.is_complaint if d else "-")
            cell(cols[5], d.escalation_required if d else "-")
            cols[6].markdown(badge(d.case_status if d else "Failed"), unsafe_allow_html=True)
            with cols[7].popover("Details", use_container_width=True):
                if not d:
                    st.error(r.error or "Processing failed.")
                else:
                    s = r.summary
                    st.markdown("**Extracted record**")
                    st.markdown(
                        f"- **Customer:** {d.customer_name or '-'}\n"
                        f"- **Email:** {d.email or '-'}\n"
                        f"- **Phone:** {d.phone_number or '-'}\n"
                        f"- **Issue summary:** {d.issue_summary or d.issue_description}\n"
                        f"- **Resolution provided:** {d.resolution_provided or '-'}\n"
                        f"- **Supporting documents:** {d.supporting_document_available}")
                    st.markdown("**Management summary**")
                    st.markdown(
                        f"- **Overview:** {s.case_overview}\n"
                        f"- **Key issue:** {s.key_issue}\n"
                        f"- **Action taken:** {s.action_taken}\n"
                        f"- **Current status:** {s.current_status}\n"
                        f"- **Recommended next action:** {s.recommended_next_action}")
            delete_control(cols[8], r.file_name, "rep")
    page_controls("rep_page", page, pages, len(results))
    csv_bytes = pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
    st.download_button("Export Report (CSV)", csv_bytes, file_name="consolidated_report.csv", mime="text/csv")

    # ------------------------------------------------------------ 03 emails
    section("03", "Customer Response Emails", "Review each draft, then send it to the customer.")
    mails = [r for r in results if r.status == "Success" and r.email]
    if not mails:
        st.caption("No customer emails were generated.")
    else:
        start, end, page, pages = page_window(len(mails), "mail_page")
        widths = [0.5, 2.0, 1.6, 2.2, 2.6, 0.9, 1.6, 0.9, 0.9]
        head_row(["No.", "Reference Complaint File", "Customer Name", "Customer Email", "Email Subject",
                  "Preview", "Delivery Status", "Send", "Remove"], widths)
        for i, r in enumerate(mails[start:end], start + 1):
            with st.container(border=True):
                cols = st.columns(widths, vertical_alignment="center")
                cell(cols[0], i, muted=True)
                cell(cols[1], r.file_name)
                cell(cols[2], r.data.customer_name or "-")
                cell(cols[3], r.data.email or "(no email address)", muted=not r.data.email)
                cell(cols[4], r.email.subject)
                with cols[5].popover("View", use_container_width=True):
                    st.caption(f"Generated by: {'template' if r.email_mode == 'template' else 'AI'}")
                    st.markdown(f"**Subject:** {r.email.subject}")
                    st.text(r.email.body)
                cols[6].markdown(badge(ss.sent.get(r.file_name, "Not sent")), unsafe_allow_html=True)
                cols[7].button("Resend" if r.file_name in ss.sent else "Send", key=f"send_{r.file_name}",
                               disabled=not r.data.email, on_click=send_one, args=(r.file_name,),
                               use_container_width=True)
                delete_control(cols[8], r.file_name, "mail")
        page_controls("mail_page", page, pages, len(mails))
