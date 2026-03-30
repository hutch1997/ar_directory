import pdfplumber
import re
from datetime import datetime, timedelta
from dateutil import parser as dateparser


def parse_eling_date(raw: str):
    """
    Parse Eling-format dates like '23Mar26' (DDMmmYY) → datetime.date
    The value always appears at the END of a merged two-column line.
    """
    raw = raw.strip()
    try:
        return datetime.strptime(raw, "%d%b%y").date()
    except ValueError:
        pass
    try:
        return dateparser.parse(raw).date()
    except Exception:
        return None


def last_token(line: str) -> str:
    """Return the last whitespace-separated token on a line."""
    parts = line.strip().split()
    return parts[-1] if parts else ''


def extract_invoice_data(pdf_path: str) -> dict:
    """
    Extract structured data from an Eling Plastic Products invoice PDF.

    The PDF is two-column. pdfplumber merges left + right columns into one
    line, so label keywords land on one line and their VALUES are either:
      (a) the last token on the SAME line  (DATE:, INVOICE #, ORDER #, ACCOUNT #)
      (b) the NEXT line entirely           (company name after BILL TO:)

    Confirmed line layout from raw extraction:
      "345 KING STREET WEST DATE:"          → date label; value on next line end
      "INGERSOLL, ONTARIO, CANADA 23Mar26"  → last token = date value
      "Phone 905-662-6962 INVOICE #"        → invoice label; value on next line end
      "sales@elingplastic.com ... 26020"    → last token = invoice number
      "ORDER #"                             → order label; next line = "Bill To: XXXXXX"
      "Bill To: 5003487266"                 → last token = order number
      "PO BOX 7100 ACCOUNT #"              → account label; value on next line end
      "WINNIPEG, MANITOBA, CANADA 2037"    → last token = account number
      "ACKLANDS-GRAINGER INC."             → company name (line after Bill To line)
    """
    data = {
        'company_name':   None,
        'invoice_number': None,
        'order_number':   None,
        'account_number': None,
        'date_created':   None,
        'due_date':       None,
        'amount_due':     None,
        'balance':        None,
    }

    with pdfplumber.open(pdf_path) as pdf:
        full_text = '\n'.join(page.extract_text() or '' for page in pdf.pages)

    lines = [l.strip() for l in full_text.splitlines() if l.strip()]

    for i, line in enumerate(lines):
        upper = line.upper()

        # ── DATE ──────────────────────────────────────────────────────────────
        # Label line ends with "DATE:" — value is last token of the NEXT line
        # e.g. next line: "INGERSOLL, ONTARIO, CANADA 23Mar26"
        if upper.endswith('DATE:') and data['date_created'] is None:
            if i + 1 < len(lines):
                token = last_token(lines[i + 1])
                data['date_created'] = parse_eling_date(token)

        # ── INVOICE # ─────────────────────────────────────────────────────────
        # Label line ends with "INVOICE #" — value is last token of the NEXT line
        # e.g. next line: "sales@elingplastic.com - our new email 26020"
        if upper.endswith('INVOICE #') and data['invoice_number'] is None:
            if i + 1 < len(lines):
                data['invoice_number'] = last_token(lines[i + 1])

        # ── ORDER # ───────────────────────────────────────────────────────────
        # Label line is exactly "ORDER #" — value is last token of the NEXT line
        # e.g. next line: "Bill To: 5003487266"
        if upper.strip() == 'ORDER #' and data['order_number'] is None:
            if i + 1 < len(lines):
                data['order_number'] = last_token(lines[i + 1])

        # ── ACCOUNT # ─────────────────────────────────────────────────────────
        # Label line ends with "ACCOUNT #" — value is last token of the NEXT line
        # e.g. next line: "WINNIPEG, MANITOBA, CANADA 2037"
        if upper.endswith('ACCOUNT #') and data['account_number'] is None:
            if i + 1 < len(lines):
                data['account_number'] = last_token(lines[i + 1])

        # ── COMPANY NAME ──────────────────────────────────────────────────────
        # "Bill To: XXXXXX" line appears after ORDER #.
        # The company name is on the line AFTER the "Bill To:" line.
        # e.g. line i  : "Bill To: 5003487266"
        #      line i+1: "ACKLANDS-GRAINGER INC."
        if re.match(r'^BILL\s*TO\s*:', upper) and data['company_name'] is None:
            if i + 1 < len(lines):
                data['company_name'] = lines[i + 1].strip()

        # ── TOTAL DUE ─────────────────────────────────────────────────────────
        # Value is on the same line: "TOTAL DUE $107.35"
        if re.search(r'TOTAL\s+DUE', upper) and data['amount_due'] is None:
            match = re.search(r'\$?([\d,]+\.\d{2})', line)
            if match:
                data['amount_due'] = float(match.group(1).replace(',', ''))

    # Due date = date created + 30 days (net 30 terms)
    if data['date_created']:
        data['due_date'] = data['date_created'] + timedelta(days=30)

    # Opening balance = full amount due
    if data['amount_due'] is not None:
        data['balance'] = data['amount_due']

    return data
