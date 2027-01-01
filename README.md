# The Invoice That Almost Got Paid: Sindhuja Bikkannagari

## The problem, in my words
The Problem is that the in a city council the clerks manually reviews incoming supplier invoices , which tales a lot of time and causes issues like math mismatches. If duplicate invoices are received , the same payment can happen twice or multiple times . Because this process is done manually , wrong entries are also possible . 
To solve the problem of wrong entries, math mismatches , and blurry invoices , we need to build an AI tool that analyzes the invoices. If everything is correct, it enters the data into the database , it something goes wrong ,it alerts us. Most importantly , the AI should not be the final decision maker , the final decision must always be made by humans.

## Questions I asked (and the answers), and questions I'd still ask
* **Questions I considered & answered:**
  * *Should AI alone decide if an invoice is valid?* NO, AI can make math mistakes or get tricked into approving bad data. I used Gemini to pull text from the document, and then wrote fixed code rules to check the math, look for duplicates, and verify image quality.
  * *How should overrides work safely?* Overrides are off by default so a clerk cannot approve a flagged invoice by mistake. To approve one anyway, they have to click an override option and type a quick reason so there is a record of why it was approved.
* **Questions I'd still ask the team:**
  * Should approved invoices go straight into the main accounting software instead of saving to a local file?
  * Are there extra rules we need to check, like matching purchase orders (PO's),checking vendor tax rates, or needing a manager's approval for large amounts?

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
1.1. **Clone the repository and open the folder:**
   ```bash
   git clone https://github.com/sindhuja-bikkannagari/AI-Invoice-Verification-System.git
   cd AI-Invoice-Verification-System
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   ```
   * **Windows (PowerShell):**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
     *(If PowerShell blocks this, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, then try activating again.)*
   * **Mac / Linux:**
     ```bash
     source venv/bin/activate
     ```

3. **Install the required packages:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Add your Gemini API key:**
   Create a folder named `.streamlit` inside the project folder, then create a file inside it named `secrets.toml` with this line:
   ```toml
   GEMINI_API_KEY = "your_api_key_here"
   ```

5. **Run the app:**
   ```bash
   streamlit run app.py
   ```
   The app will open automatically in your browser.

## How I checked it works :
So , I have took sample invoices from google in which one was correct , one was blurry , and one of the sample made mathematical mistake in total amount and i also checked for duplicates . In this way I verified and checked hoe is it working . 

## How I used AI tools : 
AI inside the app: I used Google Gemini only to read the uploaded invoices and pull out the text and numbers. For the actual checking (math, dates, duplicates, and blurry scans), I used normal Python rules so the app never guesses or makes mistakes on approvals.
AI while building: I used AI to help write the starter code faster, think through edge cases (like defaulting red-flag overrides to **No** for safety), and fix setup and deployment issues on GitHub and Streamlit Cloud.
What I checked myself: I made the final design choices, tested every rule on real sample invoices, checked the live link in an Incognito window to make sure anyone can open it, and kept my API key safe using `.gitignore` and Streamlit Secrets.

## What I'd do next with more time :
Adding an email alert when a fake or mismatched invoice is found.
letting users upload multiple invoices at once instead of one by one .
Automatically saving verified invoices to a database or google sheets.

## Demo :
https://drive.google.com/file/d/1WExlsWzZZZ1-ZrgqvEJ1CwdgkSbFs9nx/view?usp=drive_link


