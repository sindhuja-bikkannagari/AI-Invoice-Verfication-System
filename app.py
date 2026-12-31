import os
import json
from datetime import datetime, date
from typing import List, Optional

import streamlit as st
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from PIL import Image

# Load API key from .env (or Streamlit Secrets when deployed)
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    try:
        API_KEY = st.secrets.get("GEMINI_API_KEY")
    except Exception:
        API_KEY = None

DB_FILE = "invoices_db.json"

# ---------------------------------------------------------
# 1. Structured Output Schema (what we ask Gemini to extract)
# ---------------------------------------------------------
class LineItem(BaseModel):
    description: str = Field(default="")
    quantity: float = Field(default=1.0)
    unit_price: float = Field(default=0.0)
    amount: float = Field(default=0.0)

class InvoiceData(BaseModel):
    vendor_name: str = Field(default="")
    invoice_number: str = Field(default="")
    invoice_date: Optional[str] = Field(default=None, description="YYYY-MM-DD format if readable")
    due_date: Optional[str] = Field(default=None, description="YYYY-MM-DD format if readable")
    line_items: List[LineItem] = Field(default_factory=list)
    subtotal: float = Field(default=0.0)
    tax: float = Field(default=0.0)
    grand_total: float = Field(default=0.0)
    readability: str = Field(default="clear", description="One of: clear, blurry, partial")
    ai_notes: str = Field(default="", description="Any doubts, smudges, or missing areas spotted")

# ---------------------------------------------------------
# 2. Local Ledger Helpers (for duplicate detection)
# ---------------------------------------------------------
def load_ledger() -> list:
    if not os.path.exists(DB_FILE):
        return []
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_to_ledger(entry: dict):
    ledger = load_ledger()
    ledger.append(entry)
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=2)

# ---------------------------------------------------------
# 3. Rule-Based Verification Engine (Accuracy Layer)
# ---------------------------------------------------------
def parse_date(d_str: Optional[str]) -> Optional[date]:
    if not d_str:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(d_str.strip(), fmt).date()
        except ValueError:
            continue
    return None

def verify_invoice(data: InvoiceData, ledger: list):
    red_flags = []
    yellow_flags = []

    # Readability check
    if data.readability.lower() == "blurry":
        red_flags.append("Scan is blurry/hard to read — request a clearer copy from the supplier.")
    elif data.readability.lower() == "partial":
        yellow_flags.append("Scan appears partial/cut off — verify edges on the original document.")

    # Missing critical fields
    if not data.vendor_name.strip():
        red_flags.append("Missing vendor name.")
    if not data.invoice_number.strip():
        red_flags.append("Missing invoice number.")
    if data.grand_total <= 0:
        red_flags.append("Grand total is missing or zero.")

    # Date sanity checks
    inv_date = parse_date(data.invoice_date)
    due_date = parse_date(data.due_date)
    if not inv_date:
        yellow_flags.append("Invoice date is missing or unreadable.")
    if not due_date:
        yellow_flags.append("Due date is missing or unreadable.")
    if inv_date and due_date and due_date < inv_date:
        red_flags.append(f"Due date ({due_date}) is earlier than invoice date ({inv_date}).")
    if inv_date and inv_date > date.today():
        yellow_flags.append(f"Invoice date ({inv_date}) is in the future.")

    # Math checks (0.05 tolerance for rounding)
    tol = 0.05
    if data.line_items:
        calculated_subtotal = 0.0
        for idx, item in enumerate(data.line_items, start=1):
            expected_amt = round(item.quantity * item.unit_price, 2)
            if abs(expected_amt - item.amount) > tol:
                red_flags.append(
                    f"Line item #{idx} math mismatch: {item.quantity} × {item.unit_price} = {expected_amt}, but invoice shows {item.amount}."
                )
            calculated_subtotal += item.amount

        if data.subtotal > 0 and abs(calculated_subtotal - data.subtotal) > tol:
            red_flags.append(
                f"Subtotal mismatch: sum of line items is {calculated_subtotal:.2f}, but invoice shows {data.subtotal:.2f}."
            )
    else:
        yellow_flags.append("No individual line items extracted.")

    base_sub = data.subtotal if data.subtotal > 0 else data.grand_total - data.tax
    expected_total = round(base_sub + data.tax, 2)
    if abs(expected_total - data.grand_total) > tol:
        red_flags.append(
            f"Grand total mismatch: {base_sub:.2f} (subtotal) + {data.tax:.2f} (tax) = {expected_total:.2f}, but invoice shows {data.grand_total:.2f}."
        )

    # Two-level duplicate check
    v_norm = data.vendor_name.strip().lower()
    num_norm = data.invoice_number.strip().lower()
    for past in ledger:
        p_vendor = past.get("vendor_name", "").strip().lower()
        p_num = past.get("invoice_number", "").strip().lower()
        p_total = float(past.get("grand_total", 0))
        p_date = parse_date(past.get("invoice_date"))

        if v_norm and num_norm and v_norm == p_vendor and num_norm == p_num:
            red_flags.append(
                f"EXACT DUPLICATE: Invoice #{data.invoice_number} from '{data.vendor_name}' was already approved/logged."
            )
            break
        elif v_norm and v_norm == p_vendor and abs(p_total - data.grand_total) <= tol:
            if inv_date and p_date and abs((inv_date - p_date).days) <= 7:
                yellow_flags.append(
                    f"LIKELY DUPLICATE: Same vendor & total ({data.grand_total:.2f}) within 7 days of invoice #{past.get('invoice_number')}."
                )

    if red_flags:
        status = "RED"
    elif yellow_flags:
        status = "YELLOW"
    else:
        status = "GREEN"

    return status, red_flags, yellow_flags

# ---------------------------------------------------------
# 4. Gemini Extraction Call
# ---------------------------------------------------------
def extract_with_gemini(file_bytes: bytes, mime_type: str) -> InvoiceData:
    client = genai.Client(api_key=API_KEY)
    prompt = (
        "Extract invoice details accurately into the requested JSON schema. "
        "Convert dates to YYYY-MM-DD format if possible. "
        "Set readability to 'blurry' if the image/scan is hard to read, 'partial' if cut off, else 'clear'. "
        "Do NOT fix math errors on the invoice—extract the exact numbers printed on the document."
    )
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=InvoiceData,
            temperature=0.0,
        ),
    )
    return InvoiceData.model_validate_json(response.text)

# ---------------------------------------------------------
# 5. Streamlit UI
# ---------------------------------------------------------
st.set_page_config(page_title="Council Invoice Verifier", layout="wide")
st.title("🧾 City Council Invoice Verification Tool")
st.caption("AI extracts the fields • Deterministic rules verify math & duplicates • Human makes the final call")

if "uploader_key" not in st.session_state:
    st.session_state["uploader_key"] = 0
if "session_log" not in st.session_state:
    st.session_state["session_log"] = []
if not API_KEY:
    st.error("GEMINI_API_KEY not found. Add it to your .env file (or Streamlit secrets).")
    st.stop()

uploaded_file = st.file_uploader(
    "Upload supplier invoice (PDF, PNG, JPG)",
    type=["pdf", "png", "jpg", "jpeg"],
    key=f"uploader_{st.session_state['uploader_key']}",
)

if uploaded_file:
    file_bytes = uploaded_file.read()
    mime_type = uploaded_file.type or "application/pdf"

    col_left, col_right = st.columns([1, 1.2])

    with col_left:
        st.subheader("Uploaded Invoice")
        if mime_type.startswith("image/"):
            st.image(Image.open(uploaded_file), use_container_width=True)
        else:
            st.info(f"PDF uploaded: **{uploaded_file.name}** ({len(file_bytes)//1024} KB)")

    if st.button("🔍 Analyze Invoice", type="primary"):
        with st.spinner("Extracting fields and running verification checks..."):
            try:
                extracted = extract_with_gemini(file_bytes, mime_type)
                st.session_state["extracted"] = extracted
                st.session_state["last_file"] = uploaded_file.name
            except Exception as e:
                st.error(f"Extraction error: {e}")

    if "extracted" in st.session_state and st.session_state.get("last_file") == uploaded_file.name:
        data: InvoiceData = st.session_state["extracted"]
        ledger = load_ledger()
        status, red_flags, yellow_flags = verify_invoice(data, ledger)

        with col_right:
            st.subheader("Verification Verdict")
            if status == "GREEN":
                st.success("✅ **GREEN — Safe to Approve** (No issues found by automated checks)")
            elif status == "YELLOW":
                st.warning("⚠️ **YELLOW — Needs a Quick Human Look**")
            else:
                st.error("🛑 **RED — Hold: Action Needed**")

            for r in red_flags:
                st.markdown(f"- 🔴 {r}")
            for y in yellow_flags:
                st.markdown(f"- 🟡 {y}")
            if data.ai_notes:
                st.info(f"**AI Note:** {data.ai_notes}")

            st.subheader("Extracted Fields (Editable by Clerk)")
            vendor = st.text_input("Vendor Name", value=data.vendor_name)
            inv_num = st.text_input("Invoice Number", value=data.invoice_number)
            c1, c2 = st.columns(2)
            inv_dt = c1.text_input("Invoice Date (YYYY-MM-DD)", value=data.invoice_date or "")
            due_dt = c2.text_input("Due Date (YYYY-MM-DD)", value=data.due_date or "")

            c3, c4, c5 = st.columns(3)
            subtotal = c3.number_input("Subtotal", value=float(data.subtotal), format="%.2f")
            tax = c4.number_input("Tax", value=float(data.tax), format="%.2f")
            total = c5.number_input("Grand Total", value=float(data.grand_total), format="%.2f")

            if data.line_items:
                st.markdown("**Line Items**")
                st.dataframe([item.model_dump() for item in data.line_items], use_container_width=True)

            if status == "RED":
                st.warning("This invoice has red flag(s). Do you still want to approve and enter it into the ledger?")
                override = st.radio(
                    "Override red flag and proceed?",
                    options=["No", "Yes"],
                    index=0,
                    horizontal=True,
                )
                if override == "Yes":
                    reason = st.text_input("Reason for override (optional, saved for audit)")
                    if st.button("✅ Approve & Log to Ledger (Override)"):
                        save_to_ledger({
                            "vendor_name": vendor,
                            "invoice_number": inv_num,
                            "invoice_date": inv_dt,
                            "due_date": due_dt,
                            "subtotal": subtotal,
                            "tax": tax,
                            "grand_total": total,
                            "status_before_approval": f"{status} (OVERRIDDEN)",
                            "override_reason": reason,
                            "approved_at": datetime.now().isoformat(timespec="seconds"),
                        })
                        st.success(f"Approved and logged invoice **{inv_num}** (with override).")
                        st.session_state["session_log"].append({
                       "invoice_number": inv_num or "N/A",
                       "vendor_name": vendor or "Unknown",
                       "grand_total": total,
                       "outcome": "Approved (Override)",
                       "issues": "; ".join(red_flags + yellow_flags) if (red_flags or yellow_flags) else "None",
                       "timestamp": datetime.now().isoformat(timespec="seconds"),})
                else:
                    if st.button("📌 Hold & Add to Follow-up Summary"):
                        st.session_state["session_log"].append({
                            "invoice_number": inv_num or "N/A",
                            "vendor_name": vendor or "Unknown",
                            "grand_total": total,
                            "outcome": "RED — Held",
                            "issues": "; ".join(red_flags),
                        })
                        st.info(f"Held **{inv_num or 'invoice'}** and added it to your batch summary below.")  
            else:
                if st.button("✅ Approve & Log to Ledger"):
                    save_to_ledger({
                        "vendor_name": vendor,
                        "invoice_number": inv_num,
                        "invoice_date": inv_dt,
                        "due_date": due_dt,
                        "subtotal": subtotal,
                        "tax": tax,
                        "grand_total": total,
                        "status_before_approval": status,
                        "approved_at": datetime.now().isoformat(timespec="seconds"),
                    })
                    st.success(f"Approved and logged invoice **{inv_num}** for payment.")
                    st.session_state["session_log"].append({
                     "invoice_number": inv_num or "N/A",
                     "vendor_name": vendor or "Unknown",
                     "grand_total": total,
                     "outcome": "Approved",
                     "issues": "; ".join(yellow_flags) if yellow_flags else "None",
                 })
    st.divider()
    b_next, b_done = st.columns(2)
    if b_next.button("➡️ Next Invoice"):
        st.session_state.pop("extracted", None)
        st.session_state.pop("last_file", None)
        st.session_state["uploader_key"] += 1
        st.rerun()
    if b_done.button("🏁 Finish Batch & View Summary"):
        st.session_state["show_summary"] = True

with st.expander("📊 Batch Summary (For Vendor Follow-up)", expanded=st.session_state.get("show_summary", False)):
    log = st.session_state["session_log"]
    if log:
        total_seen = len(log)
        approved_cnt = sum(1 for x in log if x["outcome"].startswith("Approved"))
        held_list = [x for x in log if x["outcome"].startswith("RED")]

        m1, m2, m3 = st.columns(3)
        m1.metric("Invoices Reviewed", total_seen)
        m2.metric("Entered in Ledger", approved_cnt)
        m3.metric("Red-Flagged / Held", len(held_list))

        if held_list:
            st.markdown("**Action Required — Invoices to Email Suppliers:**")
            st.dataframe(held_list, use_container_width=True)
        else:
            st.success("All reviewed invoices in this batch are clear!")

        if st.button("🔄 Start New Batch"):
            st.session_state["session_log"] = []
            st.session_state["show_summary"] = False
            st.rerun()
    else:
        st.write("No invoices processed in this batch yet.")
with st.expander("📋 Approved Ledger (`invoices_db.json`)"):
    ledger_data = load_ledger()
    if ledger_data:
        st.dataframe(ledger_data, use_container_width=True)

        # Pick a single entry to remove
        options = [
            f"{i}: {item.get('invoice_number', 'N/A')} — {item.get('vendor_name', 'Unknown')} ({item.get('grand_total', 0):.2f})"
            for i, item in enumerate(ledger_data)
        ]
        selected = st.selectbox("Select an entry to remove", options)
        selected_idx = int(selected.split(":")[0])

        c_del, c_clr = st.columns(2)
        if c_del.button("🗑️ Delete Selected Entry"):
            ledger_data.pop(selected_idx)
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(ledger_data, f, indent=2)
            st.success("Entry deleted.")
            st.rerun()

        if c_clr.button("🧹 Clear Entire Ledger"):
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)
            st.success("Ledger cleared.")
            st.rerun()
    else:
        st.write("No invoices approved yet.")      