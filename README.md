# ResolveLens - AI Complaint & Case Processing

ResolveLens reads customer complaint documents (`.txt`, `.pdf`, `.docx`) and turns each one into a
structured record, a customer response email, a management case summary and a consolidated report.
Use it from the command line or from a single-page web application.

## How it works

```
document --> loaders.py --> text
                              |
                              v
        [1] ONE extraction call (full document)  ->  ComplaintData (Pydantic)
                              |
          +-------------------+--------------------+
          v                                        v
 Customer email                          [2] Management summary
 template (default, no AI call)          small AI call, extracted data only
 or AI call (EMAIL_MODE=llm)             (the document is NOT sent again)
          +-------------------+--------------------+
                              v
        writers.py --> output/ (JSON, emails, summaries, final_report.csv)
```

* **One document, one big call.** Only the extraction call receives the document. Everything else is built
  from the extracted data, which saves tokens and prevents invented facts in the email.
* **Template email.** `templates/customer_email.txt` is filled with the extracted values. Edit that file to
  change the wording; no code change is needed.
* **Report from the same data.** The CSV report, JSON files and web tables all use the extracted record.
* **Provider independent.** OpenAI, Gemini, Ollama (free, local) or an offline `mock` mode.

## Project structure

```
app.py                     Web application (Streamlit)
main.py                    Command-line entry point
templates/customer_email.txt   Editable customer email template
resolvelens/
  config.py  schemas.py  loaders.py  prompts.py  llm.py  mock_llm.py
  templating.py  workflow.py  writers.py  emailer.py  uploads.py  logger.py
data/                      Input documents (uploads from the web app are saved here)
output/                    Generated results
scripts/generate_samples.py    Recreates the 5 sample documents
```

## Setup

```bash
python -m venv venv
source venv/bin/activate              # Windows PowerShell: venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env                  # Windows: copy .env.example .env
```

## Run

**Web application**
```bash
python -m streamlit run app.py        # opens http://localhost:8501
```
**Command line**
```bash
python main.py --provider mock                       # offline demo, no API key
python main.py --provider gemini --email-mode template
python main.py --provider openai --email-mode llm
```
Stop the web app with `Ctrl + C` in the terminal.

**Real AI providers** (set in `.env`)
* OpenAI: `LLM_PROVIDER=openai`, `OPENAI_API_KEY=...`
* Gemini: `LLM_PROVIDER=gemini`, `GOOGLE_API_KEY=...`
* Free and local: install Ollama, `ollama pull llama3.1`, `LLM_PROVIDER=ollama`

## Email template

Edit `templates/customer_email.txt`. Placeholders:

| Placeholder | Filled with |
|---|---|
| `{customer_name}` | Extracted name (or "Valued Customer") |
| `{issue_brief}` | Short phrase describing the issue |
| `{issue_summary}` | Extracted summary of the concern |
| `{resolution_or_status}` | Resolution provided, or current status, built only from extracted facts |
| `{team_name}`, `{company_name}` | `SUPPORT_TEAM_NAME` and `COMPANY_NAME` in `.env` |

The first line `Subject: ...` is the email subject. Do not use other curly braces in the template.
Choose `EMAIL_MODE=template` (default) or `llm` in `.env`, with `--email-mode`, or in the web sidebar.

## Web application

1. **Document Intake**: upload files (max 50 MB each). They are saved in `data/`; if a name already exists a
   number is added (`complaint_001_1.txt`). The table shows the saved name, original name, format, size and
   status. **Generate Analysis** is disabled, with an error, until at least one file is added. Analyzed files
   are marked *Already Analyzed* and skipped next time.
2. **Consolidated Report**: summary cards, a paged table (10 per page), a *Details* view with the full record
   and management summary, and a CSV export.
3. **Customer Response Emails**: paged table with *Reference Complaint File*, customer details, subject,
   preview, delivery status and a **Send** button per row.
4. **Delete**: every table has a *Delete* action (with confirmation). It removes the file from `data/`, from
   all tables and deletes its generated outputs.

**Sending emails** only simulates unless `SMTP_*` is set in `.env` (Gmail needs an App Password). While
testing, set `TEST_RECIPIENT=you@example.com` so every email goes to you.

## Design decisions

* Structured output with Pydantic and `Literal` types gives validated, consistent data; missing values stay null.
* The workflow is split into small steps (extract, summarize, email) instead of one giant prompt.
* Documents are processed in parallel with a thread pool; one failing file never stops the batch.
* Retries with exponential backoff; rotating log file in `logs/run.log`.

## Known limitations

Scanned (image-only) PDFs need OCR. "Already Analyzed" markers last only for the browser session.
Retries cover all exceptions and could be limited to transient errors.

*Sample output in `output/` was generated with the offline `mock` provider. Developed with AI assistance;
reviewed and extended by the author.*
