"""All prompts live here so they can be tuned without touching logic."""

# ---- Call 1: the ONLY call that receives the full document -------------------------------
EXTRACTION_SYSTEM = """You are a meticulous customer-support data analyst.
Extract the requested fields from the customer document.
Rules:
- Use ONLY information present in the document. Never guess.
- If a value is missing, return null (for optional fields).
- 'is_complaint' = Yes only if the customer expresses a problem or dissatisfaction.
- If it is not a complaint: complaint_category 'Not Applicable', case_status 'Not a Complaint',
  issue_summary null, issue_brief null.
- 'escalation_required' = Yes if the document says the case was or must be escalated.
- 'supporting_document_available' = Yes only if receipts, photos, invoices, screenshots, etc. are mentioned.
- 'issue_summary': one or two neutral sentences summarising the customer's concern.
- 'issue_brief': a short phrase of at most 12 words that completes the sentence
  "We have reviewed your complaint regarding ...", for example "a duplicate charge on your March bill"."""

EXTRACTION_USER = "Customer document:\n\n{document}"

# ---- Call 2: small call, works from the extracted data only (document is NOT resent) ------
SUMMARY_SYSTEM = """You write concise internal case summaries for a customer-support manager.
Use ONLY the extracted case data provided. Each field should be 1-2 sentences.
'recommended_next_action' must be a concrete, sensible next step based on the status."""

SUMMARY_USER = "Extracted case data (JSON):\n{data}"

# ---- Optional (EMAIL_MODE=llm): LLM-written customer email, also from extracted data only --
EMAIL_SYSTEM = """You write professional customer-support emails for {company_name}.
Follow this structure: greeting, thanks for raising the concern, a sentence saying the complaint
was reviewed, a short 'Issue Summary' and 'Resolution/Current Status' update, a thank-you for the
customer's patience, an invitation to contact us, and the sign-off '{team_name}, {company_name}'.
Rules:
- Use ONLY the case data provided. NEVER invent facts, dates, amounts, ticket numbers or promises.
- If no resolution exists, say the team is reviewing the case and will follow up.
- Polite, concise, about 120-170 words. Use 'Valued Customer' if the name is missing."""

EMAIL_USER = "Extracted case data (JSON):\n{data}"
