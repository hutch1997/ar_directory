# AR Directory

Accounts receivable web app for tracking invoices extracted from Eling Plastic Products PDFs.

## Setup

### 1. Install dependencies

```bash
cd ar_directory
pip install -r requirements.txt
```

### 2. Run the app

```bash
python app.py
```

Then open your browser to: **http://127.0.0.1:5000**

---

## Usage

### Uploading Invoices
- Click **Upload** in the nav bar
- Select one or multiple PDF invoices (hold Ctrl/Cmd for bulk)
- The system will auto-extract: Company Name, Invoice #, Order #, Account #, Date Created, Due Date (+30 days), and Amount Due

### Tracking Payments
- Click any invoice row to open the detail view
- Use the **Log a Payment** form to record partial or full payments
- The balance updates automatically

### Overdue Invoices
- Any invoice past its due date with a remaining balance is highlighted in red
- Use the **Overdue** filter tab on the main screen to view only overdue invoices

### Searching
- Use the search bar to filter by company name, invoice #, order #, or account #

---

## Project Structure

```
ar_directory/
├── app.py          # Flask routes
├── models.py       # SQLAlchemy models (Invoice, Payment)
├── extractor.py    # pdfplumber PDF parsing logic
├── requirements.txt
├── uploads/        # Saved PDF files
├── instance/
│   └── ar_directory.db   # SQLite database (auto-created)
└── templates/
    ├── base.html
    ├── index.html
    ├── upload.html
    ├── upload_results.html
    └── invoice_detail.html
```

## Tuning the Extractor

If invoice labels ever change, edit `extractor.py`. The key patterns to update are:

| Field       | Search pattern in extractor.py      |
|-------------|--------------------------------------|
| Invoice #   | `INVOICE\s*#`                        |
| Order #     | `ORDER\s*#`                          |
| Account #   | `ACCOUNT\s*#`                        |
| Date        | `DATE:`                              |
| Company     | `BILL\s*TO\s*:`                      |
| Total Due   | `TOTAL\s+DUE`                        |
| Due Date    | Calculated: Date Created + 30 days   |
