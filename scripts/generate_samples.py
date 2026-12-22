"""Create 5 sample documents (.txt, .pdf, .docx) in ./data"""
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)

DOCS = {
"complaint_001": """CUSTOMER COMPLAINT FORM
Customer Name: Priya Sharma
Email: priya.sharma@example.com
Phone: +91 98765 43210
Complaint: Yes
Category: Billing
Product/Service: Premium Broadband Plan
Issue: I was charged twice for my March bill (INR 1,499 two times) and my account shows a negative balance.
Resolution: Duplicate charge reversed; refund will reflect in 5-7 working days.
Escalation: No
Supporting Documents: Yes - bank statement screenshot attached
Status: Resolved
""",
"complaint_002": """CUSTOMER COMPLAINT FORM
Customer Name: Rahul Verma
Email: rahul.verma@example.com
Phone: +91 91234 56789
Complaint: Yes
Category: Delivery
Product/Service: Wireless Headphones Model X200
Issue: Order was supposed to arrive in 3 days but it has been 3 weeks. Tracking has shown 'in transit' since the 2nd of the month.
Resolution: None yet
Escalation: Yes - escalated to the logistics manager
Supporting Documents: No
Status: Escalated
""",
"complaint_003": """CUSTOMER COMPLAINT FORM
Customer Name: Anita Desai
Email: anita.desai@example.com
Phone: Not provided
Complaint: Yes
Category: Product Defect
Product/Service: Smart Water Heater 15L
Issue: The heater stopped heating after two weeks and shows error code E4. Photos of the error display were shared.
Resolution: Technician visit scheduled; replacement unit to be issued if repair fails.
Escalation: No
Supporting Documents: Yes - photos and invoice
Status: In Progress
""",
"complaint_004": """CUSTOMER COMPLAINT FORM
Customer Name: Michael Brown
Email: m.brown@example.com
Phone: +1 555 0100
Complaint: Yes
Category: Service Quality
Product/Service: Customer Support Hotline
Issue: I waited on hold for 55 minutes and the agent disconnected the call without resolving my password reset issue.
Resolution: None
Escalation: No
Supporting Documents: No
Status: Open
""",
"complaint_005": """CUSTOMER FEEDBACK NOTE
Customer Name: Sneha Iyer
Email: sneha.iyer@example.com
Phone: +91 99887 76655
Complaint: No
Issue: Wanted to thank the team for the quick installation of my fibre connection and to ask about upgrade plans.
Resolution: N/A
Escalation: No
Supporting Documents: No
""",
}

# .txt
for name in ("complaint_001", "complaint_004", "complaint_005"):
    (DATA / f"{name}.txt").write_text(DOCS[name], encoding="utf-8")

# .pdf
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

styles = getSampleStyleSheet()
story = []
for line in DOCS["complaint_002"].splitlines():
    story += [Paragraph(line.replace("&", "&amp;"), styles["Normal"]), Spacer(1, 6)]
SimpleDocTemplate(str(DATA / "complaint_002.pdf"), pagesize=letter).build(story)

# .docx
import docx
d = docx.Document()
for line in DOCS["complaint_003"].splitlines():
    d.add_paragraph(line)
d.save(DATA / "complaint_003.docx")
print("Sample files written to", DATA)
