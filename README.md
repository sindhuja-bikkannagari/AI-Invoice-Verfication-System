# The Invoice That Almost Got Paid: Sindhuja Bikkannagari

## The problem, in my words
Accounts payable clerks at a city council manually review incoming supplier invoices (PDFs and scanned images). Errors like math mismatches, duplicate invoice numbers, invalid due dates, or blurry/cut-off scans can lead to incorrect or duplicate payments. This tool automates the first pass using AI extraction paired with deterministic validation rules, while keeping a human clerk in the loop to inspect, edit, approve, or hold invoices before they enter the ledger.

## Questions I asked (and the answers), and questions I'd still ask
* **Questions I considered & answered:**
  * *Should AI alone decide if an invoice is valid?* No—LLMs can miscalculate arithmetic or hallucinate approvals. I used Gemini strictly for structured field extraction and wrote deterministic Python rules for all math, date, duplicate, and readability checks.
  * *How should overrides be handled for safety?* Overrides default to **No** so clerks cannot accidentally bypass a red-flagged invoice without making an intentional decision and optionally logging an audit reason.
* **Questions I'd still ask the team:**
  * Should approved invoices integrate with an existing ERP/accounting database instead of a local JSON ledger?
  * Are there vendor-specific tax rates, purchase order (PO) matching rules, or approval thresholds (e.g., dual sign-off above a certain amount) that should be enforced?

## Assumptions I made
* Invoices are uploaded as single-file PDF, PNG, or JPG documents.
* Exact duplicate detection checks against previously approved invoice numbers stored in `invoices_db.json`; likely duplicates flag the same vendor and amount within a 7-day window.
* Readability and partial/cut-off scan issues are flagged conservatively so a clerk always verifies uncertain scans.

## What I built and how to run it
* **Live App:** https://city-council-invoice-verifier.streamlit.app
* **Tech Stack:** Streamlit, Google Gemini (`google-genai`), Pydantic, Pillow, `python-dotenv`
* **Key Features:**
  * **Structured AI Extraction:** Extracts vendor name, invoice number, invoice/due dates, line items, subtotal, tax, grand total, and scan readability.
  * **Deterministic Verification Rules:**
    * **RED Flags (Errors):** Math mismatches, exact duplicate invoice numbers, missing required fields (vendor, invoice number, total), blurry/unreadable scans, or due dates earlier than invoice dates.
    * **YELLOW Flags (Warnings):** Partial/cut-off scans, missing/unreadable dates, future invoice dates, missing line-item breakdowns, or likely duplicates.
    * **GREEN (Clear):** Zero red or yellow flags—ready to log.
  * **Human-in-the-Loop Overrides:** Clerks can inspect and edit extracted fields, approve with an optional audit reason, or hold red-flagged invoices for supplier follow-up.
  * **Sequential Batch Workflow & Summary:** Use **Next Invoice** to reset cleanly, approve into `invoices_db.json`, and click **Finish Batch & View Summary** to review totals and held invoices.

### Run Locally
1. Clone the repository and create a virtual environment:
   ```bash
   git clone https://github.com/sindhuja-bikkannagari/AI-Invoice-Verification-System.git
   cd AI-Invoice-Verification-System
   python -m venv venv
   .\venv\Scripts\Activate.ps1

## How I checked it works :
So , I have took sample invoices from google in which one was correct , one was blurry , and one of the sample made mathematical mistake in total amount and i also checked for duplicates . In this way I verified and checked hoe is it working . 

## How I used AI tools : 
AI inside the app:** I used Google Gemini only to read the uploaded invoices and pull out the text and numbers. For the actual checking (math, dates, duplicates, and blurry scans), I used normal Python rules so the app never guesses or makes mistakes on approvals.
AI while building:** I used AI to help write the starter code faster, think through edge cases (like defaulting red-flag overrides to **No** for safety), and fix setup and deployment issues on GitHub and Streamlit Cloud.
What I checked myself:** I made the final design choices, tested every rule on real sample invoices, checked the live link in an Incognito window to make sure anyone can open it, and kept my API key safe using `.gitignore` and Streamlit Secrets.

## What I'd do next with more time :
Adding an email alert when a fake or mismatched invoice is found.
letting users upload multiple invoices at once instead of one by one .
Automatically saving verified invoices to a database or google sheets.

## Demo :
https://drive.google.com/file/d/1WExlsWzZZZ1-ZrgqvEJ1CwdgkSbFs9nx/view?usp=drive_link


