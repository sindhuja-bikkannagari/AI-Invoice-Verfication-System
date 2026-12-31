# City Council Invoice Verification Tool

An AI-assisted, human-in-the-loop invoice verification web app built with **Streamlit** and **Google Gemini**. It extracts structured fields from uploaded supplier invoices, runs deterministic math/date/duplicate checks, and lets accounts payable clerks approve, override, or hold invoices in a batch workflow.

## Key Features
- **Structured AI Extraction:** Extracts vendor name, invoice number, invoice/due dates, line items, subtotal, tax, grand total, and scan readability from PDF, PNG, and JPG invoices using Gemini.
- **Deterministic Verification Rules:**
  - **RED Flags (Errors):** Math mismatches, exact duplicate invoice numbers, missing required fields (vendor, invoice number, total), blurry/unreadable scans, or due dates earlier than invoice dates. Overrides default to **No** for safety.
  - **YELLOW Flags (Warnings):** Partial/cut-off scans, missing/unreadable dates, future invoice dates, missing line-item breakdowns, or likely duplicates (same vendor and amount within 7 days).
  - **GREEN (Clear):** Zero red or yellow flags—ready to log.
- **Human-in-the-Loop Overrides:** Clerks can inspect and edit extracted fields, approve with an optional audit reason, or hold red-flagged invoices for follow-up.
- **Sequential Batch Workflow & Summary:** Use **Next Invoice** to reset the uploader cleanly and **Finish Batch & View Summary** to review total invoices processed, approved into `invoices_db.json`, and held/red-flagged for supplier follow-up.

## Local Setup
1. Clone the repository and create a virtual environment:
   ```bash
   python -m venv venv
   .\venv\Scripts\Activate.ps1